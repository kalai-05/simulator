import { Injectable } from '@angular/core';
// Type-only imports: erased entirely at compile time, so referencing
// ExcelJS.Workbook / jsPDF as *types* below costs nothing at runtime. The
// actual libraries are loaded via dynamic import() inside exportExcel()/
// exportPdf() instead of a static top-level import, so jspdf + its
// html2canvas/canvg dependency chain (~1.4MB, see docs/) and exceljs only
// download the moment a user actually clicks "Export", not as part of the
// Reports page's own lazy chunk.
import type ExcelJS from 'exceljs';
import type { jsPDF } from 'jspdf';

import { ReportChartImages, ReportData } from '../models/report.model';

const BRAND_COLOR: [number, number, number] = [21, 101, 192]; // matches the Material azure theme

/** jspdf-autotable augments the jsPDF instance with `lastAutoTable` as a
 * side effect rather than a typed return value — this is the officially
 * documented way to read a table's ending Y position afterward. */
interface JsPdfWithAutoTable extends jsPDF {
  lastAutoTable: { finalY: number };
}

@Injectable({ providedIn: 'root' })
export class ReportExportService {
  // --- CSV --------------------------------------------------------------

  /** A single flat summary row-set — CSV is inherently tabular, so unlike
   * Excel/PDF this deliberately doesn't attempt to also carry the raw log
   * rows (that's what the Excel export's extra sheets are for). */
  exportCsv(data: ReportData): void {
    const rows: [string, string | number][] = [
      ['Report', 'AI-Native 6G Green Network Simulator'],
      ['Simulation Run', data.run.name],
      ['Mode', data.run.ai_enabled ? 'AI-Optimized' : 'Baseline'],
      ['Status', data.run.status],
      ['Horizon (hours)', data.run.horizon_hours],
      ['Step Size (minutes)', data.run.step_size_minutes],
      ['Generated At', data.generatedAt.toISOString()],
      ['', ''],
      ['-- Simulation Summary --', ''],
      ['Total Energy (kWh)', data.result?.total_energy_kwh ?? ''],
      ['Total CO2 (kg)', data.result?.total_co2_kg ?? ''],
      ['Baseline Energy (kWh)', data.result?.baseline_energy_kwh ?? ''],
      ['Energy Saved (%)', data.result?.energy_saving_pct ?? ''],
      ['CO2 Saved (kg)', data.result?.co2_saving_kg ?? ''],
      ['Avg PRB Utilization (%)', data.result?.avg_prb_utilization_pct ?? ''],
      ['SLA Violations', data.result?.sla_violations ?? ''],
      ['', ''],
      ['-- Energy Summary --', ''],
      ['Total Energy (kWh)', round(data.energySummary.totalEnergyKwh)],
      ['Average Power (W)', round(data.energySummary.avgPowerWatts)],
      ['Peak Power (W)', round(data.energySummary.peakPowerWatts)],
      ['Minimum Power (W)', round(data.energySummary.minPowerWatts)],
      ['Readings', data.energySummary.readingCount],
      ['', ''],
      ['-- Carbon Summary --', ''],
      ['Total CO2 (kg)', round(data.carbonSummary.totalCo2Kg)],
      ['Average Grid Intensity (gCO2/kWh)', round(data.carbonSummary.avgIntensityGco2Kwh)],
      ['Minimum Grid Intensity (gCO2/kWh)', round(data.carbonSummary.minIntensityGco2Kwh)],
      ['Maximum Grid Intensity (gCO2/kWh)', round(data.carbonSummary.maxIntensityGco2Kwh)],
      ['Readings', data.carbonSummary.readingCount],
    ];

    const csv = rows.map((row) => row.map(csvEscape).join(',')).join('\r\n');
    // A UTF-8 BOM so Excel (which otherwise guesses the encoding, badly)
    // opens the file with correct characters instead of mojibake.
    downloadBlob(['﻿' + csv], `${filenameFor(data)}.csv`, 'text/csv;charset=utf-8');
  }

  // --- Excel --------------------------------------------------------------

  /** Three sheets: a formatted Summary (the same metrics as the CSV/PDF,
   * for a quick read), plus raw Energy/Carbon log sheets — the reason to
   * reach for Excel over CSV in the first place is exactly this: multiple
   * sheets and the full underlying data for pivot tables/further analysis. */
  async exportExcel(data: ReportData): Promise<void> {
    const { default: ExcelJSRuntime } = await import('exceljs');
    const workbook = new ExcelJSRuntime.Workbook();
    workbook.creator = 'AI-Native 6G Green Network Simulator';
    workbook.created = data.generatedAt;

    this.buildSummarySheet(workbook, data);
    this.buildEnergyLogsSheet(workbook, data);
    this.buildCarbonLogsSheet(workbook, data);

    const buffer = await workbook.xlsx.writeBuffer();
    downloadBlob(
      [buffer],
      `${filenameFor(data)}.xlsx`,
      'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    );
  }

  private buildSummarySheet(workbook: ExcelJS.Workbook, data: ReportData): void {
    const sheet = workbook.addWorksheet('Summary');
    sheet.columns = [{ width: 34 }, { width: 26 }];

    sheet.mergeCells('A1:B1');
    const title = sheet.getCell('A1');
    title.value = 'AI-Native 6G Green Network Simulator — Simulation Report';
    title.font = { bold: true, size: 14, color: { argb: 'FFFFFFFF' } };
    title.fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FF1565C0' } };
    title.alignment = { vertical: 'middle' };
    sheet.getRow(1).height = 26;

    sheet.addRow(['Generated', data.generatedAt.toLocaleString()]);
    sheet.addRow(['Simulation Run', data.run.name]);
    sheet.addRow(['Mode', data.run.ai_enabled ? 'AI-Optimized' : 'Baseline']);
    sheet.addRow(['Status', data.run.status]);
    sheet.addRow(['Horizon', `${data.run.horizon_hours}h @ ${data.run.step_size_minutes}min steps`]);
    sheet.addRow([]);

    this.addSectionHeader(sheet, 'Simulation Summary');
    sheet.addRow(['Total Energy (kWh)', data.result?.total_energy_kwh ?? '—']);
    sheet.addRow(['Total CO2 (kg)', data.result?.total_co2_kg ?? '—']);
    sheet.addRow(['Baseline Energy (kWh)', data.result?.baseline_energy_kwh ?? '—']);
    sheet.addRow(['Energy Saved (%)', data.result?.energy_saving_pct ?? '—']);
    sheet.addRow(['CO2 Saved (kg)', data.result?.co2_saving_kg ?? '—']);
    sheet.addRow(['Avg PRB Utilization (%)', data.result?.avg_prb_utilization_pct ?? '—']);
    sheet.addRow(['SLA Violations', data.result?.sla_violations ?? '—']);
    sheet.addRow([]);

    this.addSectionHeader(sheet, 'Energy Summary');
    sheet.addRow(['Total Energy (kWh)', round(data.energySummary.totalEnergyKwh)]);
    sheet.addRow(['Average Power (W)', round(data.energySummary.avgPowerWatts)]);
    sheet.addRow(['Peak Power (W)', round(data.energySummary.peakPowerWatts)]);
    sheet.addRow(['Minimum Power (W)', round(data.energySummary.minPowerWatts)]);
    sheet.addRow(['Readings', data.energySummary.readingCount]);
    sheet.addRow([]);

    this.addSectionHeader(sheet, 'Carbon Summary');
    sheet.addRow(['Total CO2 (kg)', round(data.carbonSummary.totalCo2Kg)]);
    sheet.addRow(['Average Grid Intensity (gCO2/kWh)', round(data.carbonSummary.avgIntensityGco2Kwh)]);
    sheet.addRow(['Minimum Grid Intensity (gCO2/kWh)', round(data.carbonSummary.minIntensityGco2Kwh)]);
    sheet.addRow(['Maximum Grid Intensity (gCO2/kWh)', round(data.carbonSummary.maxIntensityGco2Kwh)]);
    sheet.addRow(['Readings', data.carbonSummary.readingCount]);
  }

  private addSectionHeader(sheet: ExcelJS.Worksheet, title: string): void {
    const row = sheet.addRow([title]);
    row.font = { bold: true, color: { argb: 'FF1565C0' } };
  }

  private buildEnergyLogsSheet(workbook: ExcelJS.Workbook, data: ReportData): void {
    const sheet = workbook.addWorksheet('Energy Logs');
    sheet.columns = [
      { header: 'Time Step', key: 'time_step', width: 12 },
      { header: 'Recorded At', key: 'recorded_at', width: 24 },
      { header: 'Base Station ID', key: 'base_station_id', width: 38 },
      { header: 'Power (W)', key: 'power_watts', width: 14 },
      { header: 'Energy (kWh)', key: 'energy_kwh', width: 14 },
      { header: 'Power State', key: 'power_state', width: 18 },
    ];
    sheet.getRow(1).font = { bold: true };
    sheet.getRow(1).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFE3F2FD' } };
    for (const log of data.energyLogs) {
      sheet.addRow(log);
    }
  }

  private buildCarbonLogsSheet(workbook: ExcelJS.Workbook, data: ReportData): void {
    const sheet = workbook.addWorksheet('Carbon Logs');
    sheet.columns = [
      { header: 'Time Step', key: 'time_step', width: 12 },
      { header: 'Recorded At', key: 'recorded_at', width: 24 },
      { header: 'Base Station ID', key: 'base_station_id', width: 38 },
      { header: 'CO2 Emitted (g)', key: 'co2_emitted_grams', width: 16 },
      { header: 'Grid Intensity (gCO2/kWh)', key: 'grid_carbon_intensity_gco2_kwh', width: 24 },
    ];
    sheet.getRow(1).font = { bold: true };
    sheet.getRow(1).fill = { type: 'pattern', pattern: 'solid', fgColor: { argb: 'FFE8F5E9' } };
    for (const log of data.carbonLogs) {
      sheet.addRow(log);
    }
  }

  // --- PDF ------------------------------------------------------------------

  /** A presentation-quality document: branded header, three summary tables,
   * then a Charts section with the on-screen visualisations embedded as
   * static images (a <canvas> can't be written into a PDF byte stream
   * directly — see ChartComponent.toBase64Image()). */
  async exportPdf(data: ReportData, images: ReportChartImages): Promise<void> {
    const [{ jsPDF: JsPDFRuntime }, { default: autoTable }] = await Promise.all([
      import('jspdf'),
      import('jspdf-autotable'),
    ]);
    const doc = new JsPDFRuntime({ unit: 'pt', format: 'a4' }) as JsPdfWithAutoTable;
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const margin = 40;

    this.drawHeader(doc, data, pageWidth);
    let y = 110;

    y = this.drawSectionTitle(doc, 'Simulation Summary', margin, y);
    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      head: [['Metric', 'Value']],
      body: [
        ['Run Name', data.run.name],
        ['Mode', data.run.ai_enabled ? 'AI-Optimized' : 'Baseline'],
        ['Status', data.run.status],
        ['Horizon', `${data.run.horizon_hours}h @ ${data.run.step_size_minutes}min steps`],
        ['Total Energy', fmt(data.result?.total_energy_kwh, 'kWh', 2)],
        ['Total CO2', fmt(data.result?.total_co2_kg, 'kg', 2)],
        ['Energy Saved', fmt(data.result?.energy_saving_pct, '%', 1)],
        ['CO2 Saved', fmt(data.result?.co2_saving_kg, 'kg', 2)],
        ['Avg PRB Utilization', fmt(data.result?.avg_prb_utilization_pct, '%', 1)],
        ['SLA Violations', String(data.result?.sla_violations ?? '—')],
      ],
      headStyles: { fillColor: BRAND_COLOR },
      styles: { fontSize: 9 },
    });
    y = doc.lastAutoTable.finalY + 24;

    y = this.drawSectionTitle(doc, 'Energy Summary', margin, y);
    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      head: [['Metric', 'Value']],
      body: [
        ['Total Energy', fmt(data.energySummary.totalEnergyKwh, 'kWh', 2)],
        ['Average Power', fmt(data.energySummary.avgPowerWatts, 'W', 1)],
        ['Peak Power', fmt(data.energySummary.peakPowerWatts, 'W', 1)],
        ['Minimum Power', fmt(data.energySummary.minPowerWatts, 'W', 1)],
        ['Readings', String(data.energySummary.readingCount)],
      ],
      headStyles: { fillColor: BRAND_COLOR },
      styles: { fontSize: 9 },
    });
    y = doc.lastAutoTable.finalY + 24;

    y = this.drawSectionTitle(doc, 'Carbon Summary', margin, y);
    autoTable(doc, {
      startY: y,
      margin: { left: margin, right: margin },
      head: [['Metric', 'Value']],
      body: [
        ['Total CO2', fmt(data.carbonSummary.totalCo2Kg, 'kg', 2)],
        ['Average Grid Intensity', fmt(data.carbonSummary.avgIntensityGco2Kwh, 'gCO2/kWh', 1)],
        ['Minimum Grid Intensity', fmt(data.carbonSummary.minIntensityGco2Kwh, 'gCO2/kWh', 1)],
        ['Maximum Grid Intensity', fmt(data.carbonSummary.maxIntensityGco2Kwh, 'gCO2/kWh', 1)],
        ['Readings', String(data.carbonSummary.readingCount)],
      ],
      headStyles: { fillColor: BRAND_COLOR },
      styles: { fontSize: 9 },
    });

    this.drawChartsSection(doc, images, margin, pageWidth, pageHeight);
    this.drawPageNumbers(doc, pageWidth, pageHeight, margin);

    doc.save(`${filenameFor(data)}.pdf`);
  }

  private drawHeader(doc: jsPDF, data: ReportData, pageWidth: number): void {
    const margin = 40;
    doc.setFillColor(...BRAND_COLOR);
    doc.rect(0, 0, pageWidth, 80, 'F');
    doc.setTextColor(255, 255, 255);
    doc.setFontSize(18);
    doc.text('AI-Native 6G Green Network Simulator', margin, 32);
    doc.setFontSize(11);
    doc.text(`Simulation Report — ${data.run.name}`, margin, 52);
    doc.setFontSize(9);
    doc.text(`Generated ${data.generatedAt.toLocaleString()}`, margin, 68);
    doc.setTextColor(0, 0, 0);
  }

  private drawSectionTitle(doc: jsPDF, title: string, x: number, y: number): number {
    doc.setFontSize(13);
    doc.setFont('helvetica', 'bold');
    doc.setTextColor(...BRAND_COLOR);
    doc.text(title, x, y);
    doc.setFont('helvetica', 'normal');
    doc.setTextColor(0, 0, 0);
    return y + 14;
  }

  private drawChartsSection(
    doc: JsPdfWithAutoTable,
    images: ReportChartImages,
    margin: number,
    pageWidth: number,
    pageHeight: number,
  ): void {
    const charts: [string, string | null][] = [
      ['Energy Over Time', images.energyChart],
      ['Carbon Over Time', images.carbonChart],
      ['AI Decisions Distribution', images.aiDecisionsChart],
    ];
    const available = charts.filter(([, image]) => image !== null);
    if (available.length === 0) {
      return;
    }

    doc.addPage();
    let y = margin;
    y = this.drawSectionTitle(doc, 'Charts', margin, y);

    const chartWidth = pageWidth - margin * 2;
    const chartHeight = chartWidth * 0.45;

    for (const [caption, image] of available) {
      if (y + chartHeight + 30 > pageHeight - margin) {
        doc.addPage();
        y = margin;
      }
      doc.setFontSize(11);
      doc.setFont('helvetica', 'bold');
      doc.text(caption, margin, y);
      doc.setFont('helvetica', 'normal');
      y += 14;
      doc.addImage(image as string, 'PNG', margin, y, chartWidth, chartHeight);
      y += chartHeight + 28;
    }
  }

  private drawPageNumbers(doc: jsPDF, pageWidth: number, pageHeight: number, margin: number): void {
    const pageCount = doc.getNumberOfPages();
    for (let i = 1; i <= pageCount; i++) {
      doc.setPage(i);
      doc.setFontSize(8);
      doc.setTextColor(120);
      doc.text(`Page ${i} of ${pageCount}`, pageWidth - margin, pageHeight - 20, { align: 'right' });
    }
  }
}

function round(value: number): number {
  return Math.round(value * 100) / 100;
}

function fmt(value: number | null | undefined, unit: string, decimals: number): string {
  return value === null || value === undefined ? '—' : `${value.toFixed(decimals)} ${unit}`;
}

function csvEscape(value: string | number): string {
  const str = String(value);
  return /[",\r\n]/.test(str) ? `"${str.replace(/"/g, '""')}"` : str;
}

function filenameFor(data: ReportData): string {
  const slug = data.run.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
  const date = data.generatedAt.toISOString().slice(0, 10);
  return `report-${slug || 'run'}-${date}`;
}

function downloadBlob(parts: BlobPart[], filename: string, mimeType: string): void {
  const blob = new Blob(parts, { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
