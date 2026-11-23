import React, { useEffect, useState } from 'react';
import { AppShell, BarChart, LineChart, DataGrid } from '@yoraito/ui';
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

  return (
    <AppShell title="yoraito-reporting" nav={[{ label: 'Dashboard', href: '/', active: true }]} actions={<span>{status}</span>}>
      <h1 style={{ fontSize: 20, marginBottom: 12 }}>KPI Dashboard</h1>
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