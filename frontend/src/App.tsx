import React, { useEffect, useState, useRef } from 'react';
import { AppShell, BarChart, LineChart, DataGrid, FileDrop } from '@yoraito/ui';
import type { Column } from '@yoraito/ui';

interface Kpi {
  code: string;
  name: string;
  formula: string;
  category: string;
}

interface LineageRow {
  kpi_id: string;
  period: string;
  source_id: string;
  source_type: string;
  source_system?: string;
}

export default function App() {
  const [kpis, setKpis] = useState<Kpi[]>([]);
  const [status, setStatus] = useState('loading');
  const [selected, setSelected] = useState<Kpi | null>(null);
  const [lineage, setLineage] = useState<LineageRow[]>([]);
  const [msg, setMsg] = useState('');
  const [aiText, setAiText] = useState('');
  const [aiQuestion, setAiQuestion] = useState('');
  const [aiAnswer, setAiAnswer] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetch('/api/health').then(r => r.json()).then(d => setStatus(`ok v${d.version}`)).catch(() => setStatus('error'));
    fetch('/api/kpis').then(r => r.json()).then(setKpis).catch(() => {});
  }, []);

  useEffect(() => {
    if (!selected) { setLineage([]); return; }
    fetch(`/api/lineage/${selected.code}`).then(r => r.json()).then(setLineage).catch(() => setLineage([]));
  }, [selected]);

  const columns: Column<any>[] = [
    { key: 'code', header: 'Code' },
    { key: 'name', header: 'Name' },
    { key: 'category', header: 'Category' },
  ];

  const chartData = kpis.slice(0, 6).map((k, i) => ({ label: k.code, value: (i + 1) * 10 }));

  const uploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append('file', f);
    const r = await fetch('/api/ingest?dataset=report_cells', { method: 'POST', body: fd });
    const d = await r.json();
    setMsg(`Ingested ${d.ingested} rows into ${d.dataset}`);
  };

  const genMis = async () => {
    const r = await fetch('/api/reports/mis', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'MIS', rows: [] }) });
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'mis.xlsx'; a.click();
    setMsg('MIS workbook downloaded');
  };

  const genBoardPack = async () => {
    const r = await fetch('/api/reports/board_pack', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Board Pack', lines: ['Revenue: 50000', 'Net Income: 25000'], commentary: 'Revenue grew 20%.' }) });
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'board_pack.pdf'; a.click();
    setMsg('Board pack PDF downloaded');
  };

  const genCommentary = async () => {
    const r = await fetch('/api/ai/commentary', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ data: { revenue: 50000, net_income: 25000, cogs: 15000 } }) });
    const d = await r.json();
    setAiText(d.commentary || d.detail || 'no response');
  };

  const runAiQuery = async () => {
    const r = await fetch('/api/ai/query', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ question: aiQuestion, tenant_id: 'default' }) });
    const d = await r.json();
    setAiAnswer(JSON.stringify(d, null, 2));
  };

  return (
    <AppShell title="yoraito-reporting" nav={[{ label: 'Dashboard', href: '/', active: true }]} actions={<span>{status}</span>}>
      <h1 style={{ fontSize: 20, marginBottom: 12 }}>KPI Dashboard</h1>
      <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
        <input type="file" ref={fileRef} onChange={uploadFile} style={{ display: 'none' }} accept=".json" />
        <button onClick={() => fileRef.current?.click()} style={{ padding: '6px 12px' }}>Upload JSON</button>
        <button onClick={genMis} style={{ padding: '6px 12px' }}>Generate MIS</button>
        <button onClick={genBoardPack} style={{ padding: '6px 12px' }}>Generate Board Pack</button>
      </div>
      {msg && <div style={{ marginBottom: 12, color: '#4ade80' }}>{msg}</div>}
      <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
        <button onClick={genCommentary} style={{ padding: '6px 12px' }}>AI Commentary</button>
        <input value={aiQuestion} onChange={e => setAiQuestion(e.target.value)} placeholder="Ask a question..." style={{ padding: '6px 12px', flex: 1 }} />
        <button onClick={runAiQuery} style={{ padding: '6px 12px' }}>AI Query</button>
      </div>
      {aiText && <div style={{ marginBottom: 12, padding: 12, border: '1px solid #334', borderRadius: 8, whiteSpace: 'pre-wrap' }}>{aiText}</div>}
      {aiAnswer && <pre style={{ marginBottom: 12, padding: 12, border: '1px solid #334', borderRadius: 8, fontSize: 12, overflow: 'auto' }}>{aiAnswer}</pre>}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16, marginBottom: 16 }}>
        <BarChart data={chartData} title="KPI overview" />
        <LineChart data={chartData} title="KPI trend" />
      </div>
      <DataGrid rows={kpis as any} columns={columns} pageSize={10} onRowClick={(r: any) => setSelected(r as Kpi)} />
      {selected && (
        <div style={{ marginTop: 16, padding: 12, border: '1px solid #334', borderRadius: 8 }}>
          <h2>Drill-down: {selected.code} — {selected.name}</h2>
          <p style={{ fontSize: 12, color: '#999' }}>Formula: {selected.formula}</p>
          <h3 style={{ fontSize: 14, marginTop: 8 }}>Lineage</h3>
          {lineage.length === 0 ? <p>No lineage records.</p> : (
            <ul>{lineage.map((l, i) => <li key={i}>{l.source_type}: {l.source_id} ({l.source_system})</li>)}</ul>
          )}
          <button onClick={() => setSelected(null)} style={{ marginTop: 8 }}>Close</button>
        </div>
      )}
    </AppShell>
  );
}