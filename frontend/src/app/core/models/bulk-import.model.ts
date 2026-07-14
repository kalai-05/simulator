/** Mirrors the backend app/schemas/bulk.py contract. */
export interface BulkRowError {
  row: number;
  message: string;
}

export interface BulkImportResult {
  total: number;
  created: number;
  failed: number;
  errors: BulkRowError[];
}

export type ImportFieldType = 'string' | 'number' | 'integer' | 'boolean' | 'enum' | 'datetime';

/** One column an import file may contain. `key` doubles as the API field name
 * and the expected CSV/Excel header, so the round-trip with the export/template
 * is exact. */
export interface ImportField {
  key: string;
  type: ImportFieldType;
  required: boolean;
  enumValues?: readonly string[];
  /** Inclusive numeric bounds, mirroring the backend schema's Field(ge/le=…)
   * so the preview flags out-of-range values instead of deferring to the
   * server. Cross-field rules (e.g. min<=max) still validate server-side. */
  min?: number;
  max?: number;
  /** Value written into the downloadable template's example row. */
  example: string | number | boolean;
  hint?: string;
}

export interface ImportConfig {
  entitySingular: string;
  entityPlural: string;
  fields: ImportField[];
}

/** A source row after client-side coercion + validation, ready to preview. */
export interface PreviewRow {
  index: number; // 1-based position in the source file
  raw: Record<string, unknown>;
  record: Record<string, unknown>;
  errors: string[]; // empty => valid
}
