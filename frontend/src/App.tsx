import React, { useEffect, useState, useRef } from 'react';
import { AppShell, BarChart, LineChart, DataGrid } from '@yoraito/ui';
import type { Column } from '@yoraito/ui';

interface Kpi { code: string; name: string; formula: string; category: string; glossary?: string; }

export default function App() {
  const [kpis, setKpis] = useState<Kpi[]>([]);
  const [status, setStatus] = useState('loading');
  const [selected, setSelected] = useState<Kpi | null>(null);
  const [lineage, setLineage] = useState<any[]>([]);
  const [msg, setMsg] = useState('');
  const [aiText, setAiText] = useState('');
  const [aiQuestion, setAiQuestion] = useState('');
  const [aiAnswer, setAiAnswer] = useState('');
  const [aiStatus, setAiStatus] = useState<any>(null);
  const [aiSaveMsg, setAiSaveMsg] = useState('');
  const [aiForm, setAiForm] = useState({ provider: 'auto', model: '', base_url: '', api_key: '' });
  const [tab, setTab] = useState('dashboard');
  const [reportData, setReportData] = useState<any>(null);
  const [contentLib, setContentLib] = useState<any[]>([]);
  const [reportSections, setReportSections] = useState<string[]>([]);
  const [reportTitle, setReportTitle] = useState('My Report');
  const [orientation, setOrientation] = useState('portrait');
  const [pageSize, setPageSize] = useState('A4');
  const [brandName, setBrandName] = useState('');
  const [savedReports, setSavedReports] = useState<string[]>([]);
  const [contentFilter, setContentFilter] = useState('');
  const [contentPage, setContentPage] = useState(0);
  const [dragIdx, setDragIdx] = useState<number | null>(null);
  const [result, setResult] = useState<any>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    fetch('/api/health').then(r => r.json()).then(d => setStatus(`ok v${d.version}`)).catch(() => setStatus('error'));
    fetch('/api/kpis').then(r => r.json()).then(setKpis).catch(() => {});
    fetch('/api/content_library').then(r => r.json()).then(setContentLib).catch(() => {});
    fetch('/api/reports/list').then(r => r.json()).then(setSavedReports).catch(() => {});
    fetch('/api/ai/settings').then(r => r.json()).then((s) => {
      setAiStatus(s);
      setAiForm({ provider: s.provider || 'auto', model: s.model || '', base_url: s.base_url || '', api_key: '' });
    }).catch(() => {});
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

  const genBranded = async () => {
    const r = await fetch('/api/reports/branded', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: 'Branded Report', lines: ['Revenue: 50000'], brand: { company_name: brandName || 'Yoraito', cover_title: reportTitle } }) });
    const blob = await r.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'branded.pdf'; a.click();
    setMsg('Branded PDF downloaded');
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

  const saveAiSettings = async () => {
    const r = await fetch('/api/ai/settings', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(aiForm) });
    const d = await r.json();
    if (!r.ok) { setAiSaveMsg(d.detail || 'Could not save AI settings'); return; }
    setAiStatus(d);
    setAiForm({ provider: d.provider || 'auto', model: d.model || '', base_url: d.base_url || '', api_key: '' });
    setAiSaveMsg(d.configured ? `AI is on (${d.active_provider || d.provider}${d.model ? ' - ' + d.model : ''}).` : 'AI is off.');
  };

  const loadReport = async (kind: string) => {
    let url = '', body: any = {};
    if (kind === 'trend') { url = '/api/trend'; body = { data: [{ period: '2026-01', value: 10 }, { period: '2026-02', value: 12 }, { period: '2026-03', value: 15 }] }; }
    else if (kind === 'comparison') { url = '/api/comparison'; body = { entities: { A: { revenue: 100 }, B: { revenue: 200 } }, metric: 'revenue' }; }
    else if (kind === 'forecast') { url = '/api/forecast'; body = { data: [{ period: '2026-01', value: 10 }, { period: '2026-02', value: 12 }], periods: 3 }; }
    else if (kind === 'statements') { url = '/api/statements/profit_and_loss'; body = null; }
    else if (kind === 'cashflow') { url = '/api/cash_flow'; body = { values: { operating_cash_flow: 100, investing_cash_flow: -20, financing_cash_flow: -10, beginning_cash: 50 } }; }
    else if (kind === 'profitability') { url = '/api/profitability'; body = { values: { revenue: 100, cogs: 40, operating_expenses: 20 } }; }
    else if (kind === 'insights') { url = '/api/insights'; body = { entities: { A: { revenue: 100 }, B: { revenue: 200 } }, metrics: ['revenue'] }; }
    else if (kind === 'templates') { url = '/api/templates'; body = {}; }
    else if (kind === 'three_way') { url = '/api/forecast/three_way'; body = { values: { revenue: 100, cogs: 40, operating_expenses: 20 }, periods: 3 }; }
    else if (kind === 'divisional') { url = '/api/divisional'; body = { rows: [{ department: 'Sales', revenue: 100, expenses: 40 }, { department: 'Eng', revenue: 80, expenses: 60 }], dimension: 'department' }; }
    else if (kind === 'goalseek') { url = '/api/goalseek'; body = { target: 1000, current: 800, driver: 'revenue', sensitivity: 0.5 }; }
    const r = body ? await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }) : await fetch(url);
    const d = await r.json();
    setReportData({ kind, data: d });
  };

  const callApi = async (url: string, body: any = null, method = 'POST') => {
    const r = body ? await fetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }) : await fetch(url, { method });
    const d = await r.json();
    setResult({ url, data: d });
  };

  const addSection = (contentId: string) => setReportSections(prev => [...prev, contentId]);
  const removeSection = (idx: number) => setReportSections(prev => prev.filter((_, i) => i !== idx));
  const moveUp = (idx: number) => { if (idx === 0) return; setReportSections(prev => { const arr = [...prev]; [arr[idx - 1], arr[idx]] = [arr[idx], arr[idx - 1]]; return arr; }); };
  const moveDown = (idx: number) => { setReportSections(prev => { if (idx >= prev.length - 1) return prev; const arr = [...prev]; [arr[idx], arr[idx + 1]] = [arr[idx + 1], arr[idx]]; return arr; }); };
  const onDragStart = (idx: number) => setDragIdx(idx);
  const onDragOver = (e: React.DragEvent, idx: number) => { e.preventDefault(); if (dragIdx === null || dragIdx === idx) return; setReportSections(prev => { const arr = [...prev]; const [moved] = arr.splice(dragIdx, 1); arr.splice(idx, 0, moved); setDragIdx(idx); return arr; }); };
  const onDragEnd = () => setDragIdx(null);

  const saveReport = async () => {
    const r = await fetch('/api/reports/save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'my_report', title: reportTitle, sections: reportSections, orientation, page_size: pageSize, brand: { company_name: brandName } }) });
    const d = await r.json();
    setMsg(`Report saved: ${d.saved}`);
    fetch('/api/reports/list').then(r => r.json()).then(setSavedReports);
  };

  const loadSavedReport = async (rid: string) => {
    const r = await fetch(`/api/reports/load/${rid}`);
    const d = await r.json();
    setReportTitle(d.title || 'My Report');
    setReportSections(d.sections || []);
    setOrientation(d.orientation || 'portrait');
    setPageSize(d.page_size || 'A4');
    setBrandName(d.brand?.company_name || '');
    setMsg(`Loaded report: ${rid}`);
  };

  const renderReport = async () => {
    const r = await fetch('/api/reports/render', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: 'my_report', title: reportTitle, sections: reportSections, orientation, page_size: pageSize, brand: { company_name: brandName } }) });
    const d = await r.json();
    setMsg(`Report rendered: ${d.pdf_bytes} bytes PDF`);
  };

  const filteredContent = contentLib.filter(c => !contentFilter || c.name.toLowerCase().includes(contentFilter.toLowerCase()) || c.type.includes(contentFilter.toLowerCase()));

  const tabs = ['dashboard', 'reports', 'editor', 'consolidation', 'insights', 'ai', 'more'];

  return (
    <AppShell title="yoraito-reporting" nav={tabs.map(t => ({ label: t.charAt(0).toUpperCase() + t.slice(1), href: '#', active: tab === t }))} actions={<span>{status}</span>}>
      <div style={{ display: 'flex', gap: 8, marginBottom: 16, flexWrap: 'wrap' }}>
        {tabs.map(t => (
          <button key={t} onClick={() => setTab(t)} style={{ padding: '4px 12px', fontWeight: tab === t ? 'bold' : 'normal' }}>
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {tab === 'dashboard' && (
        <>
          <h1 style={{ fontSize: 20, marginBottom: 12 }}>KPI Dashboard</h1>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <input type="file" ref={fileRef} onChange={uploadFile} style={{ display: 'none' }} accept=".json" />
            <button onClick={() => fileRef.current?.click()} style={{ padding: '6px 12px' }}>Upload JSON</button>
            <button onClick={genMis} style={{ padding: '6px 12px' }}>Generate MIS</button>
            <button onClick={genBoardPack} style={{ padding: '6px 12px' }}>Generate Board Pack</button>
            <button onClick={genBranded} style={{ padding: '6px 12px' }}>Branded PDF</button>
          </div>
          {msg && <div style={{ marginBottom: 12, color: '#4ade80' }}>{msg}</div>}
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
        </>
      )}

      {tab === 'reports' && (
        <>
          <h1 style={{ fontSize: 20, marginBottom: 12 }}>Reports & Analysis</h1>
          <div style={{ display: 'flex', gap: 8, marginBottom: 16, flexWrap: 'wrap' }}>
            {['trend', 'comparison', 'forecast', 'statements', 'cashflow', 'profitability', 'insights', 'templates', 'three_way', 'divisional', 'goalseek'].map(k => (
              <button key={k} onClick={() => loadReport(k)} style={{ padding: '6px 12px' }}>{k.replace('_', ' ')}</button>
            ))}
          </div>
          {reportData && (
            <pre style={{ padding: 12, border: '1px solid #334', borderRadius: 8, fontSize: 12, overflow: 'auto', maxHeight: 400 }}>
              {JSON.stringify(reportData.data, null, 2)}
            </pre>
          )}
        </>
      )}

      {tab === 'editor' && (
        <>
          <h1 style={{ fontSize: 20, marginBottom: 12 }}>Report Editor (Drag & Drop)</h1>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap', alignItems: 'center' }}>
            <input value={reportTitle} onChange={e => setReportTitle(e.target.value)} placeholder="Report title" style={{ padding: '6px 12px' }} />
            <select value={orientation} onChange={e => setOrientation(e.target.value)} style={{ padding: '6px 12px' }}>
              <option value="portrait">Portrait</option>
              <option value="landscape">Landscape</option>
            </select>
            <select value={pageSize} onChange={e => setPageSize(e.target.value)} style={{ padding: '6px 12px' }}>
              <option value="A4">A4</option>
              <option value="Letter">Letter</option>
            </select>
            <input value={brandName} onChange={e => setBrandName(e.target.value)} placeholder="Brand name" style={{ padding: '6px 12px' }} />
          </div>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <button onClick={saveReport} style={{ padding: '6px 12px' }}>Save Report</button>
            <button onClick={renderReport} style={{ padding: '6px 12px' }}>Render Report</button>
            {savedReports.map(r => (
              <button key={r} onClick={() => loadSavedReport(r)} style={{ padding: '4px 8px', fontSize: 12 }}>Load: {r}</button>
            ))}
          </div>
          {msg && <div style={{ marginBottom: 12, color: '#4ade80' }}>{msg}</div>}
          <div style={{ display: 'flex', gap: 16 }}>
            <div style={{ flex: 1 }}>
              <h3 style={{ fontSize: 14, marginBottom: 8 }}>Content Library ({filteredContent.length})</h3>
              <input value={contentFilter} onChange={e => setContentFilter(e.target.value)} placeholder="Filter content..." style={{ padding: '4px 8px', marginBottom: 8, width: '100%' }} />
              <div style={{ maxHeight: 300, overflow: 'auto', border: '1px solid #334', borderRadius: 4, padding: 4 }}>
                {filteredContent.slice(contentPage * 20, (contentPage + 1) * 20).map(c => (
                  <div key={c.id} style={{ display: 'flex', justifyContent: 'space-between', padding: 4, borderBottom: '1px solid #222' }}>
                    <span style={{ fontSize: 12 }}>{c.name} <span style={{ color: '#666' }}>({c.type})</span></span>
                    <button onClick={() => addSection(c.id)} style={{ padding: '2px 6px', fontSize: 11 }}>+</button>
                  </div>
                ))}
              </div>
              <div style={{ display: 'flex', gap: 4, marginTop: 4 }}>
                <button onClick={() => setContentPage(p => Math.max(0, p - 1))} style={{ padding: '2px 6px' }}>Prev</button>
                <button onClick={() => setContentPage(p => p + 1)} style={{ padding: '2px 6px' }}>Next</button>
              </div>
            </div>
            <div style={{ flex: 1 }}>
              <h3 style={{ fontSize: 14, marginBottom: 8 }}>Report Sections ({reportSections.length}) — drag to reorder</h3>
              {reportSections.length === 0 && <p style={{ color: '#999' }}>Add sections from the content library.</p>}
              {reportSections.map((s, i) => (
                <div
                  key={i}
                  draggable
                  onDragStart={() => onDragStart(i)}
                  onDragOver={(e) => onDragOver(e, i)}
                  onDragEnd={onDragEnd}
                  style={{
                    display: 'flex', gap: 8, marginBottom: 4, alignItems: 'center', padding: 8,
                    border: dragIdx === i ? '2px solid #4ade80' : '1px solid #334',
                    borderRadius: 4, cursor: 'grab', background: dragIdx === i ? '#1a2e1a' : 'transparent',
                  }}
                >
                  <span style={{ color: '#666', fontSize: 12 }}>☰</span>
                  <span style={{ flex: 1, fontSize: 12 }}>{s}</span>
                  <button onClick={() => moveUp(i)} style={{ padding: '2px 6px' }}>↑</button>
                  <button onClick={() => moveDown(i)} style={{ padding: '2px 6px' }}>↓</button>
                  <button onClick={() => removeSection(i)} style={{ padding: '2px 6px' }}>✕</button>
                </div>
              ))}
            </div>
          </div>
        </>
      )}

      {tab === 'consolidation' && (
        <>
          <h1 style={{ fontSize: 20, marginBottom: 12 }}>Consolidation</h1>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <button onClick={() => callApi('/api/consolidation/groups', null, 'GET')} style={{ padding: '6px 12px' }}>List Groups</button>
            <button onClick={() => callApi('/api/consolidation/chart')} style={{ padding: '6px 12px' }}>Standard Chart</button>
          </div>
          {result && <pre style={{ padding: 12, border: '1px solid #334', borderRadius: 8, fontSize: 12, overflow: 'auto', maxHeight: 300 }}>{JSON.stringify(result.data, null, 2)}</pre>}
        </>
      )}

      {tab === 'insights' && (
        <>
          <h1 style={{ fontSize: 20, marginBottom: 12 }}>Insights Dashboard</h1>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <button onClick={() => callApi('/api/insights', { entities: { A: { revenue: 100 }, B: { revenue: 200 } }, metrics: ['revenue'] })} style={{ padding: '6px 12px' }}>Portfolio Summary</button>
            <button onClick={() => callApi('/api/benchmark', { entities: { A: { revenue: 100 }, B: { revenue: 200 } }, metric: 'revenue' })} style={{ padding: '6px 12px' }}>Benchmark</button>
            <button onClick={() => callApi('/api/templates')} style={{ padding: '6px 12px' }}>Templates</button>
            <button onClick={() => callApi('/api/divisional', { rows: [{ department: 'Sales', revenue: 100, expenses: 40 }, { department: 'Eng', revenue: 80, expenses: 60 }], dimension: 'department' })} style={{ padding: '6px 12px' }}>Divisional</button>
            <button onClick={() => callApi('/api/goalseek', { target: 1000, current: 800, driver: 'revenue', sensitivity: 0.5 })} style={{ padding: '6px 12px' }}>Goalseek</button>
          </div>
          {result && <pre style={{ padding: 12, border: '1px solid #334', borderRadius: 8, fontSize: 12, overflow: 'auto', maxHeight: 300 }}>{JSON.stringify(result.data, null, 2)}</pre>}
        </>
      )}

      {tab === 'ai' && (
        <>
          <h1 style={{ fontSize: 20, marginBottom: 12 }}>AI Assistant</h1>
          <section style={{ marginBottom: 18, padding: 14, border: '1px solid #334', borderRadius: 8 }}>
            <h2 style={{ fontSize: 16, marginBottom: 6 }}>AI settings</h2>
            <p style={{ fontSize: 12, marginBottom: 10 }}>
              Choose one model provider for AI commentary and queries. Settings are saved only on this computer; the API key is never shown again.
              With Ollama, nothing leaves this computer.
            </p>
            <div style={{ display: 'grid', gap: 8, maxWidth: 520 }}>
              <label>Provider
                <select value={aiForm.provider} onChange={e => setAiForm({ ...aiForm, provider: e.target.value })} style={{ width: '100%', padding: '6px 8px' }}>
                  <option value="auto">Auto (local Ollama if installed)</option>
                  <option value="ollama">Ollama (local model)</option>
                  <option value="openai">OpenAI / OpenAI-compatible</option>
                  <option value="anthropic">Anthropic (Claude)</option>
                  <option value="off">Off</option>
                </select>
              </label>
              {aiForm.provider !== 'off' && aiForm.provider !== 'anthropic' && (
                <label>Base URL (OpenAI-compatible / Ollama)
                  <input value={aiForm.base_url} onChange={e => setAiForm({ ...aiForm, base_url: e.target.value })}
                    placeholder={aiForm.provider === 'ollama' ? 'http://localhost:11434/v1' : 'https://api.openai.com/v1'}
                    style={{ width: '100%', padding: '6px 8px' }} />
                </label>
              )}
              {aiForm.provider !== 'off' && (
                <>
                  <label>Model (optional)
                    <input value={aiForm.model} onChange={e => setAiForm({ ...aiForm, model: e.target.value })} placeholder="Default for the provider"
                      style={{ width: '100%', padding: '6px 8px' }} />
                  </label>
                  <label>API key
                    <input type="password" autoComplete="off" value={aiForm.api_key} onChange={e => setAiForm({ ...aiForm, api_key: e.target.value })}
                      placeholder={aiStatus?.api_key_saved ? 'Saved - leave blank to keep it' : (aiForm.provider === 'ollama' ? 'Not needed for Ollama' : 'Paste API key')}
                      style={{ width: '100%', padding: '6px 8px' }} />
                  </label>
                </>
              )}
              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <button type="button" onClick={saveAiSettings} style={{ padding: '6px 12px' }}>Save AI settings</button>
                <span style={{ fontSize: 12 }}>{aiSaveMsg || (aiStatus ? (aiStatus.configured ? `AI is on (${aiStatus.active_provider || aiStatus.provider})` : (aiStatus.hint || 'AI is off')) : '')}</span>
              </div>
            </div>
          </section>
          <div style={{ display: 'flex', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
            <button onClick={genCommentary} style={{ padding: '6px 12px' }}>AI Commentary</button>
          </div>
          {aiText && <div style={{ marginBottom: 12, padding: 12, border: '1px solid #334', borderRadius: 8, whiteSpace: 'pre-wrap' }}>{aiText}</div>}
          <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
            <input value={aiQuestion} onChange={e => setAiQuestion(e.target.value)} placeholder="Ask a question..." style={{ padding: '6px 12px', flex: 1 }} />
            <button onClick={runAiQuery} style={{ padding: '6px 12px' }}>AI Query</button>
          </div>
          {aiAnswer && <pre style={{ marginBottom: 12, padding: 12, border: '1px solid #334', borderRadius: 8, fontSize: 12, overflow: 'auto', maxHeight: 300 }}>{aiAnswer}</pre>}
        </>
      )}
    </AppShell>
  );
}