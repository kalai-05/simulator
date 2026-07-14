import { Injectable } from '@angular/core';

import { ImportConfig, ImportField, PreviewRow } from '../models/bulk-import.model';

/**
 * Turns an uploaded CSV / Excel / JSON file into raw rows, coerces + validates
 * each row against an ImportConfig for an instant client-side preview, and
 * generates downloadable templates. The heavy exceljs dependency is loaded
 * dynamically (only when an Excel file is actually read or an Excel template
 * downloaded) so it never bloats the initial bundle.
 */
@Injectable({ providedIn: 'root' })
export class BulkImportParserService {
  /** Parse a file into raw string-keyed rows, one object per data row. */
  async parse(file: File): Promise<Record<string, unknown>[]> {
    const name = file.name.toLowerCase();
    if (name.endsWith('.json')) {
      return this.parseJson(await file.text());
    }
    if (name.endsWith('.xlsx') || name.endsWith('.xls')) {
      return this.parseExcel(file);
    }
    if (name.endsWith('.csv') || name.endsWith('.txt')) {
      return this.parseCsv(await file.text());
    }
    throw new Error('Unsupported file type. Upload a .csv, .xlsx, or .json file.');
  }

  private parseJson(text: string): Record<string, unknown>[] {
    let data: unknown;
    try {
      data = JSON.parse(text);
    } catch {
      throw new Error('The file is not valid JSON.');
    }
    const arr = Array.isArray(data)
      ? data
      : Array.isArray((data as { items?: unknown })?.items)
        ? (data as { items: unknown[] }).items
        : null;
    if (!arr) {
      throw new Error('JSON must be an array of objects (or an object with an "items" array).');
    }
    return arr.map((row) => (row && typeof row === 'object' ? { ...(row as object) } : { value: row }));
  }

  private parseCsv(text: string): Record<string, unknown>[] {
    const table = tokenizeCsv(text);
    if (table.length === 0) {
      return [];
    }
    const headers = table[0].map((h) => h.trim());
    return table
      .slice(1)
      .filter((cells) => cells.some((c) => c.trim() !== '')) // drop blank lines
      .map((cells) => {
        const record: Record<string, unknown> = {};
        headers.forEach((header, i) => {
          if (header) {
            record[header] = cells[i] ?? '';
          }
        });
        return record;
      });
  }

  private async parseExcel(file: File): Promise<Record<string, unknown>[]> {
    const { default: ExcelJS } = await import('exceljs');
    const workbook = new ExcelJS.Workbook();
    await workbook.xlsx.load(await file.arrayBuffer());
    const sheet = workbook.worksheets[0];
    if (!sheet) {
      throw new Error('The Excel file has no worksheets.');
    }

    const headers: string[] = [];
    sheet.getRow(1).eachCell((cell, col) => {
      headers[col - 1] = String(cellText(cell.value)).trim();
    });

    const records: Record<string, unknown>[] = [];
    sheet.eachRow((row, rowNumber) => {
      if (rowNumber === 1) {
        return; // header row
      }
      const record: Record<string, unknown> = {};
      let hasValue = false;
      headers.forEach((header, i) => {
        if (!header) {
          return;
        }
        const value = cellText(row.getCell(i + 1).value);
        record[header] = value;
        if (String(value).trim() !== '') {
          hasValue = true;
        }
      });
      if (hasValue) {
        records.push(record);
      }
    });
    return records;
  }

  /** Coerce + validate one batch of raw rows against a config. */
  buildPreview(rawRows: Record<string, unknown>[], config: ImportConfig): PreviewRow[] {
    return rawRows.map((raw, i) => coerceRow(raw, config, i + 1));
  }

  buildCsvTemplate(config: ImportConfig): string {
    const headers = config.fields.map((f) => f.key);
    const example = config.fields.map((f) => csvEscape(String(f.example)));
    return `${headers.join(',')}\r\n${example.join(',')}`;
  }

  async buildExcelTemplate(config: ImportConfig): Promise<Blob> {
    const { default: ExcelJS } = await import('exceljs');
    const workbook = new ExcelJS.Workbook();
    const sheet = workbook.addWorksheet('Template');
    sheet.columns = config.fields.map((f) => ({ header: f.key, key: f.key, width: 22 }));
    sheet.getRow(1).font = { bold: true };
    sheet.addRow(config.fields.reduce<Record<string, unknown>>((row, f) => ((row[f.key] = f.example), row), {}));
    const buffer = await workbook.xlsx.writeBuffer();
    return new Blob([buffer], {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
  }
}

/** exceljs cell values can be Date/rich-text/formula/hyperlink objects; reduce
 * them to a plain scalar string the coercer can handle. */
function cellText(value: unknown): unknown {
  if (value === null || value === undefined) {
    return '';
  }
  if (value instanceof Date) {
    return value.toISOString();
  }
  if (typeof value === 'object') {
    const obj = value as Record<string, unknown>;
    if ('text' in obj) return obj['text'];
    if ('result' in obj) return obj['result'];
    if ('hyperlink' in obj) return obj['hyperlink'];
    return String(value);
  }
  return value;
}

/** Coerce a raw (mostly string-keyed) row to typed values and collect any
 * validation errors, mirroring the backend create-schema rules so the preview
 * matches what the server will accept. */
function coerceRow(raw: Record<string, unknown>, config: ImportConfig, index: number): PreviewRow {
  // Case-insensitive header lookup so "Latitude" matches "latitude".
  const lookup = new Map<string, unknown>();
  for (const [k, v] of Object.entries(raw)) {
    lookup.set(k.trim().toLowerCase(), v);
  }

  const record: Record<string, unknown> = {};
  const errors: string[] = [];

  for (const field of config.fields) {
    const rawValue = lookup.get(field.key.toLowerCase());
    const isEmpty = rawValue === undefined || rawValue === null || String(rawValue).trim() === '';

    if (isEmpty) {
      if (field.required) {
        errors.push(`${field.key} is required`);
      }
      continue; // omit so backend defaults apply
    }

    const [value, error] = coerceValue(rawValue, field);
    if (error) {
      errors.push(`${field.key}: ${error}`);
    } else {
      record[field.key] = value;
    }
  }

  return { index, raw, record, errors };
}

function coerceValue(rawValue: unknown, field: ImportField): [unknown, string | null] {
  const str = String(rawValue).trim();
  switch (field.type) {
    case 'string':
      return [str, null];
    case 'number': {
      const n = Number(str);
      if (!Number.isFinite(n)) return [null, `"${str}" is not a number`];
      return rangeError(n, field) ? [null, rangeError(n, field)!] : [n, null];
    }
    case 'integer': {
      const n = Number(str);
      if (!Number.isInteger(n)) return [null, `"${str}" is not a whole number`];
      return rangeError(n, field) ? [null, rangeError(n, field)!] : [n, null];
    }
    case 'boolean': {
      const low = str.toLowerCase();
      if (['true', '1', 'yes', 'y'].includes(low)) return [true, null];
      if (['false', '0', 'no', 'n'].includes(low)) return [false, null];
      return [null, `"${str}" is not true/false`];
    }
    case 'enum':
      return field.enumValues?.includes(str)
        ? [str, null]
        : [null, `must be one of: ${field.enumValues?.join(', ')}`];
    case 'datetime': {
      const ms = Date.parse(str);
      return Number.isNaN(ms) ? [null, `"${str}" is not a valid date/time`] : [new Date(ms).toISOString(), null];
    }
    default:
      return [str, null];
  }
}

function rangeError(n: number, field: ImportField): string | null {
  if (field.min !== undefined && n < field.min) return `must be >= ${field.min}`;
  if (field.max !== undefined && n > field.max) return `must be <= ${field.max}`;
  return null;
}

function csvEscape(value: string): string {
  return /[",\r\n]/.test(value) ? `"${value.replace(/"/g, '""')}"` : value;
}

/** RFC-4180-ish CSV tokenizer: handles quoted fields, escaped quotes (""),
 * embedded commas/newlines, and both LF and CRLF line endings. */
function tokenizeCsv(text: string): string[][] {
  const rows: string[][] = [];
  let row: string[] = [];
  let field = '';
  let inQuotes = false;
  // Strip a leading UTF-8 BOM if present.
  const input = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;

  for (let i = 0; i < input.length; i++) {
    const char = input[i];
    if (inQuotes) {
      if (char === '"') {
        if (input[i + 1] === '"') {
          field += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        field += char;
      }
    } else if (char === '"') {
      inQuotes = true;
    } else if (char === ',') {
      row.push(field);
      field = '';
    } else if (char === '\n' || char === '\r') {
      if (char === '\r' && input[i + 1] === '\n') {
        i++;
      }
      row.push(field);
      rows.push(row);
      row = [];
      field = '';
    } else {
      field += char;
    }
  }
  // Flush the trailing field/row if the file didn't end with a newline.
  if (field !== '' || row.length > 0) {
    row.push(field);
    rows.push(row);
  }
  return rows;
}
