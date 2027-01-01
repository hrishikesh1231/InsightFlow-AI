import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowRight, ArrowLeft, BarChart3, Check, ChevronDown, CircleHelp, Clock3, Database, FileSpreadsheet, Globe2, Layers3, LayoutDashboard, LoaderCircle, Plus, RefreshCw, Search, Send, Settings2, ShieldCheck, Sparkles, Table2, Trash2, Save, UploadCloud, X } from "lucide-react";
import { api } from "./api";

const navItems = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "datasets", label: "Datasets", icon: Database },
  { id: "ask", label: "Ask InsightFlow", icon: Sparkles }
];

function App() {
  const [page, setPage] = useState("overview");
  const [datasets, setDatasets] = useState([]);
  const [connectors, setConnectors] = useState([]);
  const [dbStatus, setDbStatus] = useState("checking");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showImport, setShowImport] = useState(false);
  const [selectedDataset, setSelectedDataset] = useState(null);
  const [search, setSearch] = useState("");

  async function refresh() {
    setLoading(true);
    setError("");
    try {
      const [items, types, health] = await Promise.all([
        api.datasets(), api.connectors(), api.health()
      ]);
      setDatasets(items);
      setConnectors(types.connectors || []);
      setDbStatus(health.database === "connected" ? "connected" : "unavailable");
    } catch (err) {
      setDbStatus("unavailable");
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { refresh(); }, []);

  const filtered = useMemo(() => datasets.filter((item) =>
    item.name?.toLowerCase().includes(search.toLowerCase()) ||
    item.table_name?.toLowerCase().includes(search.toLowerCase())
  ), [datasets, search]);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><Activity size={20} /></div><div><strong>insightflow<span>.ai</span></strong><small>INTELLIGENCE WORKSPACE</small></div></div>
        <div className="workspace-label">WORKSPACE</div>
        <nav>{navItems.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? "active" : ""}`} onClick={() => setPage(id)}><Icon size={18} />{label}{id === "ask" && <span className="soon">SOON</span>}</button>)}</nav>
        <div className="sidebar-bottom">
          <div className="help-card"><div className="help-icon"><CircleHelp size={17} /></div><strong>Building your data workspace</strong><p>Connect a dataset to start exploring your business data.</p><button onClick={() => setShowImport(true)}>Add a dataset <ArrowRight size={14}/></button></div>
          <button className="nav-item muted"><Settings2 size={18}/> Settings <span className="soon">SOON</span></button>
          <div className="profile"><div className="avatar">H</div><div><strong>My workspace</strong><small>Personal account</small></div><ChevronDown size={15}/></div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar"><div className="breadcrumb">Workspace <span>/</span> <strong>{navItems.find(n => n.id === page)?.label}</strong></div><div className="top-actions"><div className={`connection ${dbStatus}`}><span className="status-dot"/>{dbStatus === "connected" ? "Neon connected" : dbStatus === "checking" ? "Checking database" : "Database unavailable"}</div><button className="icon-button" title="Refresh data" onClick={refresh}><RefreshCw size={17}/></button><div className="avatar small">H</div></div></header>
        <div className="content">
          {selectedDataset ? <DatasetDetail dataset={selectedDataset} onBack={() => setSelectedDataset(null)} onDeleted={() => { setSelectedDataset(null); refresh(); }} /> : <>
            {page === "overview" && <Overview datasets={datasets} loading={loading} error={error} dbStatus={dbStatus} connectors={connectors} onAdd={() => setShowImport(true)} onNavigate={setPage} onRefresh={refresh} />}
            {page === "datasets" && <Datasets datasets={filtered} loading={loading} error={error} search={search} setSearch={setSearch} onAdd={() => setShowImport(true)} onSelect={setSelectedDataset} onRefresh={refresh} />}
            {page === "ask" && <AskPage datasets={datasets} onNavigate={setPage} />}
          </>}
        </div>
        <footer><span>InsightFlow AI <span className="footer-dot">·</span> Early development build</span><span><ShieldCheck size={13}/> Your data stays in your database</span></footer>
      </main>

      {showImport && <ImportModal onClose={() => setShowImport(false)} onImported={() => { setShowImport(false); setPage("datasets"); refresh(); }} />}
    </div>
  );
}

function Overview({ datasets, loading, error, dbStatus, connectors, onAdd, onNavigate, onRefresh }) {
  const totalRows = datasets.reduce((sum, item) => sum + (item.row_count || 0), 0);
  return <>
    <div className="page-heading"><div><div className="eyebrow">YOUR ANALYTICS WORKSPACE</div><h1>Good to see you.</h1><p>Bring your data together. Ask better questions. Find what matters.</p></div><button className="primary-button" onClick={onAdd}><Plus size={17}/> Connect dataset</button></div>
    {error && <div className="alert"><strong>Could not load workspace data.</strong> {error}<button onClick={onRefresh}>Retry</button></div>}
    <div className="stats-grid">
      <Stat icon={Database} label="Connected datasets" value={loading ? "—" : datasets.length} note="Imported into your workspace" />
      <Stat icon={Table2} label="Rows available" value={loading ? "—" : totalRows.toLocaleString()} note="Across imported datasets" />
      <Stat icon={Layers3} label="Active connectors" value={connectors.length || "—"} note="Currently implemented" />
      <Stat icon={Activity} label="Database" value={dbStatus === "connected" ? "Online" : dbStatus === "checking" ? "Checking" : "Offline"} note="Neon PostgreSQL" status={dbStatus} />
    </div>
    <div className="section-row"><div><h2>Your data</h2><p>Datasets you have imported into InsightFlow AI.</p></div><button className="text-button" onClick={() => onNavigate("datasets")}>View all <ArrowRight size={15}/></button></div>
    <div className="panel dataset-panel">
      {loading ? <div className="empty-state"><LoaderCircle className="spin" size={22}/><strong>Loading your datasets…</strong></div> : datasets.length ? <div className="dataset-list">{datasets.slice(0, 5).map((item) => <DatasetRow key={item.id} item={item}/>)}</div> : <EmptyDatasets onAdd={onAdd}/>}
    </div>
    <div className="section-row connector-title"><div><h2>Get started</h2><p>Start with a public dataset. More connectors will be added over time.</p></div></div>
    <div className="connector-grid">
      <div className="connector-card"><div className="connector-icon csv"><FileSpreadsheet size={20}/></div><div><strong>Public CSV</strong><p>Import a CSV file from an approved public URL.</p><span className="available"><span/> Available now</span></div><button className="round-arrow" onClick={onAdd}><ArrowRight size={17}/></button></div>
      <div className="connector-card disabled"><div className="connector-icon bigquery"><Globe2 size={20}/></div><div><strong>BigQuery public data</strong><p>Query large public datasets without uploading them.</p><span className="coming">Planned</span></div><span className="lock-label">COMING</span></div>
    </div>
  </>;
}

function Stat({ icon: Icon, label, value, note, status }) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><div className="stat-icon"><Icon size={17}/></div></div><div className={`stat-value ${status === "connected" ? "green-text" : ""}`}>{value}</div><div className="stat-note">{note}</div></div>;
}

function EmptyDatasets({ onAdd }) {
  return <div className="empty-state"><div className="empty-art"><Database size={25}/><Plus size={14}/></div><strong>No datasets yet</strong><p>Import your first public CSV dataset to begin.</p><button className="secondary-button" onClick={onAdd}><Plus size={15}/> Add your first dataset</button></div>;
}

function DatasetRow({ item }) {
  return <div className="dataset-row"><div className="file-icon"><FileSpreadsheet size={18}/></div><div className="dataset-name"><strong>{item.name}</strong><small>{item.table_name}</small></div><div className="dataset-meta">{(item.row_count || 0).toLocaleString()} rows</div><div className="type-pill">CSV</div><div className="dataset-date">Imported dataset</div><span className="row-chevron"><ArrowRight size={16}/></span></div>;
}

function Datasets({ datasets, loading, error, search, setSearch, onAdd, onSelect, onRefresh }) {
  return <>
    <div className="page-heading"><div><div className="eyebrow">DATA MANAGEMENT</div><h1>Datasets</h1><p>Manage and inspect the data sources in your workspace.</p></div><button className="primary-button" onClick={onAdd}><Plus size={17}/> Import dataset</button></div>
    <div className="toolbar"><div className="search-box"><Search size={16}/><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search datasets…" /></div><button className="secondary-button" onClick={onRefresh}><RefreshCw size={15}/> Refresh</button></div>
    {error && <div className="alert">{error}</div>}
    <div className="panel table-panel"><div className="table-header"><strong>All datasets <span>{datasets.length}</span></strong><span>Stored in Neon PostgreSQL</span></div>
      {loading ? <div className="empty-state"><LoaderCircle className="spin"/>Loading…</div> : datasets.length ? <div className="responsive-table"><table><thead><tr><th>DATASET NAME</th><th>TABLE</th><th>ROWS</th><th>CONNECTOR</th><th>STATUS</th><th></th></tr></thead><tbody>{datasets.map(item => <tr key={item.id} onClick={() => onSelect(item)}><td><div className="table-dataset"><div className="file-icon"><FileSpreadsheet size={17}/></div><strong>{item.name}</strong></div></td><td><code>{item.table_name}</code></td><td>{(item.row_count || 0).toLocaleString()}</td><td><span className="type-pill">Public CSV</span></td><td><span className="imported-status"><Check size={13}/> Imported</span></td><td><ArrowRight size={15}/></td></tr>)}</tbody></table></div> : <EmptyDatasets onAdd={onAdd}/>}
    </div>
  </>;
}

function ImportModal({ onClose, onImported }) {
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const request = { name: name.trim(), source_url: url.trim(), connector_type: "public_csv_url" };
  async function doPreview() {
    setBusy(true); setError(""); setSuccess("");
    try { setPreview(await api.preview(request)); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  async function doImport() {
    setBusy(true); setError("");
    try {
      const result = await api.importDataset(request);
      setSuccess(`Imported ${result.row_count.toLocaleString()} rows successfully.`);
      setTimeout(onImported, 900);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  const canPreview = name.trim().length > 0 && url.trim().length > 0 && !busy;
  return <div className="modal-backdrop" onMouseDown={e => e.target === e.currentTarget && onClose()}><div className="modal import-modal">
    <div className="modal-head"><div><div className="eyebrow">NEW DATA SOURCE</div><h2>Import a public CSV</h2><p>Preview the file before saving it to your database.</p></div><button className="icon-button" onClick={onClose}><X size={18}/></button></div>
    <div className="form-field"><label>Dataset name</label><input value={name} onChange={e => {setName(e.target.value); setPreview(null);}} placeholder="e.g. Iris flower dataset"/></div>
    <div className="form-field"><label>Public CSV URL</label><input value={url} onChange={e => {setUrl(e.target.value); setPreview(null);}} placeholder="https://raw.githubusercontent.com/…"/><small>HTTPS links only. The current connector uses a small provider allowlist.</small></div>
    {error && <div className="alert compact">{error}</div>}
    {success && <div className="success-message"><Check size={16}/>{success}</div>}
    {preview && <div className="preview-box"><div className="preview-summary"><div><strong>Preview ready</strong><small>{preview.columns.length} columns · {preview.row_count_scanned.toLocaleString()} rows scanned{preview.truncated ? " · limit reached" : ""}</small></div><span className="preview-check"><Check size={15}/> Valid CSV</span></div><div className="column-chips">{preview.columns.map(c => <span key={c}>{c}</span>)}</div><div className="preview-table-wrap"><table><thead><tr>{preview.columns.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{preview.sample_rows.slice(0,3).map((row,i) => <tr key={i}>{preview.columns.map(c => <td key={c}>{String(row[c] ?? "")}</td>)}</tr>)}</tbody></table></div></div>}
    <div className="modal-actions"><button className="secondary-button" onClick={onClose}>Cancel</button><button className="secondary-button" disabled={!canPreview} onClick={doPreview}>{busy ? <LoaderCircle className="spin" size={15}/> : <Search size={15}/>} Preview</button><button className="primary-button" disabled={!preview || busy || !!success} onClick={doImport}>{busy ? <LoaderCircle className="spin" size={15}/> : <UploadCloud size={16}/>} Import dataset</button></div>
    <div className="modal-footnote"><ShieldCheck size={13}/> Max 5 MB · 100 columns · 20,000 rows. Values are currently stored as text.</div>
  </div></div>;
}

function DatasetDetail({ dataset, onBack, onDeleted }) {
  const [profile, setProfile] = useState(null);
  const [form, setForm] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [typePreview, setTypePreview] = useState(null);
  const [typeResult, setTypeResult] = useState(null);
  const [applyingTypes, setApplyingTypes] = useState(false);

  useEffect(() => {
    let active = true;
    setLoadingDetail(true);
    Promise.all([api.profile(dataset.id), api.semanticCatalog(dataset.id), api.typeConversionPreview(dataset.id)])
      .then(([profileData, semanticData, conversionData]) => {
        if (!active) return;
        setProfile(profileData);
        setTypePreview(conversionData);
        setForm({
          business_name: semanticData.business_name || "",
          description: semanticData.description || `Imported dataset: ${dataset.name}`,
          columns: semanticData.columns.map(column => ({
            original_name: column.name,
            business_name: column.business_name || "",
            description: column.description || "",
            semantic_type: column.semantic_type || "unknown",
            synonyms: (column.synonyms || []).join(", ")
          }))
        });
      })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setLoadingDetail(false); });
    return () => { active = false; };
  }, [dataset.id, dataset.name]);

  function updateColumn(index, key, value) {
    setForm(current => ({
      ...current,
      columns: current.columns.map((column, i) => i === index ? { ...column, [key]: value } : column)
    }));
  }

  async function saveCatalog(event) {
    event.preventDefault();
    setSaving(true); setError(""); setNotice("");
    try {
      const saved = await api.saveSemanticCatalog(dataset.id, {
        business_name: form.business_name.trim() || null,
        description: form.description.trim(),
        columns: form.columns.map(column => ({
          original_name: column.original_name,
          business_name: column.business_name.trim() || null,
          description: column.description.trim() || null,
          semantic_type: column.semantic_type,
          synonyms: column.synonyms.split(",").map(value => value.trim()).filter(Boolean).slice(0, 20)
        }))
      });
      setNotice("Semantic definitions saved successfully.");
      setForm(current => ({ ...current, business_name: saved.business_name || "", description: saved.description || current.description }));
    } catch (err) { setError(err.message); }
    finally { setSaving(false); }
  }

  async function createTypedCopy() {
    const invalidTotal = typePreview.columns.reduce((sum, column) => sum + column.invalid_count, 0);
    const message = invalidTotal
      ? "There are " + invalidTotal + " non-empty values that cannot be converted. They will become NULL in the typed copy. The raw source table will remain unchanged. Continue?"
      : "Create a typed analytics copy? Your original imported table will remain unchanged."; 
    if (!window.confirm(message)) return;
    setApplyingTypes(true); setError(""); setNotice("");
    try {
      const result = await api.applyTypeConversion(dataset.id);
      setTypeResult(result);
      setNotice("Typed analytics copy created. Original raw data was preserved.");
    } catch (err) { setError(err.message); }
    finally { setApplyingTypes(false); }
  }
  async function removeDataset() {
    const confirmed = window.confirm(`Permanently delete "${dataset.name}" and its imported table? This cannot be undone.`);
    if (!confirmed) return;
    setDeleting(true); setError("");
    try {
      await api.deleteDataset(dataset.id);
      onDeleted();
    } catch (err) { setError(err.message); setDeleting(false); }
  }

  return <>
    <div className="page-heading"><div><button className="text-button back-button" onClick={onBack}><ArrowLeft size={15}/> Back to datasets</button><div className="eyebrow">DATASET WORKSPACE</div><h1>{dataset.name}</h1><p>{dataset.table_name} · {(dataset.row_count || 0).toLocaleString()} imported rows</p></div><button className="danger-button" onClick={removeDataset} disabled={deleting}>{deleting ? <LoaderCircle className="spin" size={15}/> : <Trash2 size={15}/>} Delete dataset</button></div>
    {error && <div className="alert">{error}</div>}
    {notice && <div className="success-message"><Check size={15}/>{notice}</div>}
    <div className="detail-grid workspace-stats"><div><small>ROWS IMPORTED</small><strong>{(dataset.row_count || 0).toLocaleString()}</strong></div><div><small>CONNECTOR</small><strong>{dataset.connector_type}</strong></div><div><small>DATABASE TABLE</small><strong>{dataset.table_name}</strong></div></div>
    {loadingDetail ? <div className="panel empty-state"><LoaderCircle className="spin" size={22}/>Loading dataset profile…</div> : profile && form && <>
      <div className="panel workspace-panel">
        <div className="table-header"><div><strong>Data profile</strong><p className="panel-subtitle">What InsightFlow detected from the imported values.</p></div><span>{profile.columns.length} columns</span></div>
        <div className="responsive-table"><table><thead><tr><th>ORIGINAL COLUMN</th><th>DATABASE COLUMN</th><th>INFERRED TYPE</th><th>NULLS</th><th>DISTINCT</th><th>SAMPLE VALUES</th></tr></thead><tbody>{profile.columns.map(column => <tr key={column.database_name}><td>{column.name}</td><td><code>{column.database_name}</code></td><td><span className="type-pill">{column.inferred_type}</span></td><td>{column.null_count}</td><td>{column.distinct_count}</td><td className="sample-values">{column.sample_values.join(", ") || "—"}</td></tr>)}</tbody></table></div>
        <div className="hint-banner">Type inference describes the values; it does not change PostgreSQL column types. Imported CSV values are still stored as text.</div>
      </div>
      <div className="panel workspace-panel type-conversion-panel">
        <div className="table-header"><div><strong>Data types &amp; validation</strong><p className="panel-subtitle">InsightFlow scans all imported rows, not just the five displayed samples, before proposing database types.</p></div><span>{typePreview?.row_count ?? 0} rows checked</span></div>
        {typePreview && <>
          <div className="responsive-table"><table><thead><tr><th>COLUMN</th><th>PROPOSED TYPE</th><th>VALID</th><th>INVALID</th><th>EMPTY</th></tr></thead><tbody>{typePreview.columns.map(column => <tr key={column.database_name}><td>{column.name}</td><td><span className="type-pill">{column.inferred_type}</span></td><td>{column.valid_count.toLocaleString()}</td><td>{column.invalid_count ? <span className="invalid-count">{column.invalid_count.toLocaleString()}</span> : "0"}</td><td>{column.null_count.toLocaleString()}</td></tr>)}</tbody></table></div>
          {typePreview.safe_to_apply ? <div className="hint-banner">All non-empty values passed the proposed type conversion checks.</div> : <div className="warning-banner">Some non-empty values cannot be converted. If you create the typed copy, those values will become NULL there. The original raw table will remain unchanged.</div>}
          {typeResult ? <div className="success-message"><Check size={15}/>Typed table created: <code>{typeResult.typed_table_name}</code>. The raw table is preserved.</div> : <div className="type-action-row"><span className="panel-subtitle">Creates a separate analytics-ready table; does not modify the imported CSV table.</span><button className="primary-button" type="button" onClick={createTypedCopy} disabled={applyingTypes}>{applyingTypes ? <LoaderCircle className="spin" size={15}/> : <Check size={15}/>} Create typed copy</button></div>}
        </>}
      </div>      <form className="panel semantic-panel" onSubmit={saveCatalog}>
        <div className="table-header"><div><strong>Semantic catalog</strong><p className="panel-subtitle">Describe what this dataset and its columns mean. This context will later guide retrieval and SQL generation.</p></div><span>Business metadata</span></div>
        <div className="semantic-form">
          <div className="form-field"><label>Business name</label><input value={form.business_name} onChange={e => setForm({...form, business_name:e.target.value})} placeholder="e.g. Iris flower measurements"/></div>
          <div className="form-field"><label>Dataset description *</label><textarea required rows="2" value={form.description} onChange={e => setForm({...form, description:e.target.value})} placeholder="Explain what this dataset contains and how it should be interpreted."/></div>
          <div className="semantic-columns">{form.columns.map((column,index) => <div className="semantic-column" key={column.original_name}>
            <div className="semantic-column-heading"><strong>{column.original_name}</strong><span className="type-pill">{profile.columns[index]?.inferred_type || "unknown"}</span></div>
            <div className="semantic-fields">
              <div className="form-field"><label>Business name</label><input value={column.business_name} onChange={e => updateColumn(index,"business_name",e.target.value)} placeholder="Human-readable name"/></div>
              <div className="form-field"><label>Semantic type</label><select value={column.semantic_type} onChange={e => updateColumn(index,"semantic_type",e.target.value)}>{["unknown","dimension","measure","identifier","timestamp","category","attribute"].map(type => <option key={type} value={type}>{type}</option>)}</select></div>
              <div className="form-field"><label>Description</label><input value={column.description} onChange={e => updateColumn(index,"description",e.target.value)} placeholder="What does this column represent?"/></div>
              <div className="form-field"><label>Synonyms (comma separated)</label><input value={column.synonyms} onChange={e => updateColumn(index,"synonyms",e.target.value)} placeholder="e.g. flower type, class"/></div>
            </div>
          </div>)}</div>
          <div className="modal-actions"><button className="primary-button" type="submit" disabled={saving || !form.description.trim()}>{saving ? <LoaderCircle className="spin" size={15}/> : <Save size={15}/>} Save semantic catalog</button></div>
        </div>
      </form>
      <div className="source-url"><small>ORIGINAL SOURCE</small><p>{dataset.source_url}</p></div>
    </>}
  </>;
}

function AskPage({ datasets, onNavigate }) {
  const [question, setQuestion] = useState("");
  return <><div className="page-heading"><div><div className="eyebrow">AI ANALYTICS</div><h1>Ask InsightFlow</h1><p>Ask questions about your data in plain English.</p></div><span className="coming-pill"><Sparkles size={14}/> In development</span></div>
    <div className="ask-card"><div className="ask-orb"><Sparkles size={25}/></div><h2>Your data has answers.</h2><p>We're building the AI workflow that will turn your questions into safe SQL queries and evidence-backed insights.</p><div className="ask-input"><input value={question} onChange={e => setQuestion(e.target.value)} placeholder="e.g. Which products generated the most revenue?"/><button disabled title="Question answering is not implemented yet"><Send size={17}/></button></div><div className="ask-note"><Clock3 size={14}/> Question answering is not connected yet. This box is a preview, not a working chatbot.</div></div>
    <div className="section-row"><div><h2>What you'll be able to ask</h2><p>Example questions once the analytics engine is implemented.</p></div></div><div className="example-grid"><button onClick={() => setQuestion("Show me the number of records in each dataset.")}> <BarChart3 size={17}/> Show dataset record counts <ArrowRight size={14}/></button><button onClick={() => setQuestion("Which columns have missing values?")}> <Table2 size={17}/> Find missing values <ArrowRight size={14}/></button><button onClick={() => setQuestion("Show trends over time.")}> <Activity size={17}/> Find trends over time <ArrowRight size={14}/></button></div>
    {!datasets.length && <div className="hint-banner">First, <button onClick={() => onNavigate("datasets")}>import a dataset</button> so InsightFlow has data to analyse.</div>}
  </>;
}

export default App;