import React, { useEffect, useState } from 'react';
import { AppShell, BarChart, LineChart, DataGrid } from '@yoraito/ui';
import type { Column } from '@yoraito/ui';

interface Kpi {
  code: string;
  name: string;
  formula: string;
  category: string;
}

export default function App() {
  const [kpis, setKpis] = useState<Kpi[]>([]);
  const [status, setStatus] = useState('loading');

  useEffect(() => {
    fetch('/api/health').then(r => r.json()).then(d => setStatus(`ok v${d.version}`)).catch(() => setStatus('error'));
    fetch('/api/kpis').then(r => r.json()).then(setKpis).catch(() => {});
  }, []);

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
      <DataGrid rows={kpis as any} columns={columns} pageSize={10} />
    </AppShell>
  );
}