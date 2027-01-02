import { useEffect, useMemo, useState } from "react";
import { Activity, ArrowRight, ArrowLeft, BarChart3, Check, ChevronDown, CircleHelp, Clock3, Database, FileSpreadsheet, Globe2, Layers3, LayoutDashboard, LoaderCircle, Plus, Play, RefreshCw, Search, Send, Settings2, ShieldCheck, Sparkles, Table2, Trash2, Save, UploadCloud, X } from "lucide-react";
import { api } from "./api";

const navItems = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "datasets", label: "Datasets", icon: Database },
  { id: "workspaces", label: "Data Workspaces", icon: Layers3 },
  { id: "ask", label: "Ask InsightFlow", icon: Sparkles }
];

function App() {
  const [page, setPage] = useState("overview");
  const [datasets, setDatasets] = useState([]);
  const [workspaces, setWorkspaces] = useState([]);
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
      const [items, types, health, spaces] = await Promise.all([
        api.datasets(), api.connectors(), api.health(), api.workspaces()
      ]);
      setDatasets(items);
      setWorkspaces(spaces);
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
        <nav>{navItems.map(({ id, label, icon: Icon }) => <button key={id} className={`nav-item ${page === id ? "active" : ""}`} onClick={() => setPage(id)}><Icon size={18} />{label}{id === "ask" && <span className="soon">BETA</span>}</button>)}</nav>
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
            {page === "workspaces" && <Workspaces workspaces={workspaces} datasets={datasets} onRefresh={refresh} />}
            {page === "datasets" && <Datasets datasets={filtered} loading={loading} error={error} search={search} setSearch={setSearch} onAdd={() => setShowImport(true)} onSelect={setSelectedDataset} onRefresh={refresh} />}
            {page === "ask" && <AskPage datasets={datasets} workspaces={workspaces} onNavigate={setPage} />}
          </>}
        </div>
        <footer><span>InsightFlow AI <span className="footer-dot">·</span> Early development build</span><span><ShieldCheck size={13}/> Your data stays in your database</span></footer>
      </main>

      {showImport && <ImportModal onClose={() => setShowImport(false)} onImported={() => { setShowImport(false); setPage("datasets"); refresh(); }} />}
    </div>
  );
}


function Workspaces({ workspaces, datasets, onRefresh }) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [active, setActive] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [relationshipResult, setRelationshipResult] = useState(null);
  const [discovering, setDiscovering] = useState(false);
  const datasetCount = (active?.datasets || []).length;

  async function createWorkspace() {
    if (!name.trim()) return;
    setBusy(true); setError("");
    try {
      const created = await api.createWorkspace({ name: name.trim(), description: description.trim() || null });
      setName(""); setDescription(""); setActive(created); await onRefresh();
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function selectWorkspace(id) {
    setBusy(true); setError("");
    try { setActive(await api.workspace(id)); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function addDataset() {
    if (!active || !selectedDatasetId) return;
    setBusy(true); setError("");
    try { setActive(await api.addDatasetToWorkspace(active.id, selectedDatasetId)); setSelectedDatasetId(""); await onRefresh(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function removeDataset(id) {
    setBusy(true); setError("");
    try { setActive(await api.removeDatasetFromWorkspace(active.id, id)); setRelationshipResult(null); await onRefresh(); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function discoverWorkspaceRelationships() {
    if (!active) return;
    setDiscovering(true); setError(""); setRelationshipResult(null);
    try { setRelationshipResult(await api.discoverWorkspaceRelationships(active.id)); }
    catch (err) { setError(err.message); } finally { setDiscovering(false); }
  }
  const memberIds = new Set((active?.datasets || []).map(item => item.id));
  return <>
    <div className="page-heading"><div><div className="eyebrow">DATA ANALYSIS</div><h1>Data Workspaces</h1><p>Create an analysis workspace with one dataset or combine multiple datasets when your question needs them.</p></div></div>
    {error && <div className="alert">{error}</div>}
    <div className="panel workspace-panel">
      <div className="table-header"><div><strong>Create a workspace</strong><p className="panel-subtitle">For example, create “Sales analysis” to group customers and orders.</p></div></div>
      <div className="workspace-create-form">
        <input value={name} onChange={e => setName(e.target.value)} placeholder="Workspace name" maxLength={120}/>
        <input value={description} onChange={e => setDescription(e.target.value)} placeholder="Description (optional)" maxLength={2000}/>
        <button className="primary-button" disabled={busy || !name.trim()} onClick={createWorkspace}><Plus size={15}/> Create workspace</button>
      </div>
    </div>
    <div className="section-row"><div><h2>Your workspaces</h2><p>Choose a workspace to manage its datasets.</p></div><button className="text-button" onClick={onRefresh}>Refresh <RefreshCw size={14}/></button></div>
    <div className="workspace-card-grid">
      {workspaces.map(item => <button key={item.id} className={`workspace-card ${active?.id === item.id ? "selected" : ""}`} onClick={() => selectWorkspace(item.id)}><Layers3 size={18}/><strong>{item.name}</strong><small>{item.dataset_count} datasets</small></button>)}
      {!workspaces.length && <div className="panel relationship-empty">No workspaces yet. Create your first workspace above.</div>}
    </div>
    {active && <div className="panel workspace-panel">
      <div className="table-header"><div><strong>{active.name}</strong><p className="panel-subtitle">{active.description || "Datasets grouped for shared analysis."}</p></div><span>{active.dataset_count} datasets</span></div>
      <div className="workspace-add-row">
        <select value={selectedDatasetId} onChange={e => setSelectedDatasetId(e.target.value)}>
          <option value="">Select an imported dataset…</option>
          {datasets.filter(item => !memberIds.has(item.id)).map(item => <option key={item.id} value={item.id}>{item.name} · {item.row_count} rows</option>)}
        </select>
        <button className="secondary-button" disabled={busy || !selectedDatasetId} onClick={addDataset}><Plus size={14}/> Add dataset</button>
      </div>
      {active.datasets?.length ? <div className="workspace-member-list">{active.datasets.map(item => <div key={item.id}><div><strong>{item.name}</strong><small>{item.table_name} · {Number(item.row_count).toLocaleString()} rows</small></div><button className="danger-button" disabled={busy} onClick={() => removeDataset(item.id)}>Remove</button></div>)}</div> : <div className="relationship-empty">No datasets added yet. Add one dataset to prepare this workspace for analysis. You can add more later when a question requires combining data.</div>}
      <div className="workspace-relationship-action">
        <div><strong>Relationship Discovery</strong><p className="panel-subtitle">Scan only datasets in this workspace and identify likely join keys.</p></div>
        <button className="secondary-button" disabled={busy || discovering || (active.datasets || []).length < 2} onClick={discoverWorkspaceRelationships}>
          {discovering ? <LoaderCircle className="spin" size={14}/> : <RefreshCw size={14}/>}
          {discovering ? "Discovering…" : "Discover relationships"}
        </button>
      </div>
      {datasetCount < 2 && <div className="relationship-empty">Relationship discovery is unavailable with one dataset because there are no cross-dataset joins to find. Your workspace is still valid with this single dataset.</div>}\n      {relationshipResult && (relationshipResult.relationships.length ? <div className="responsive-table"><table><thead><tr><th>FROM DATASET</th><th>FROM COLUMN</th><th>TO DATASET</th><th>TO COLUMN</th><th>CONFIDENCE</th><th>EVIDENCE</th></tr></thead><tbody>{relationshipResult.relationships.map((item, index) => <tr key={index}><td>{item.source_dataset_name}</td><td><code>{item.source_column}</code></td><td>{item.target_dataset_name}</td><td><code>{item.target_column}</code></td><td><span className="type-pill">{Math.round(item.confidence * 100)}%</span></td><td className="semantic-description">{item.evidence}</td></tr>)}</tbody></table></div> : <div className="relationship-empty">{relationshipResult.message || "No likely relationships found."}</div>)}
      {relationshipResult && <div className="semantic-footer"><ShieldCheck size={14}/><span>Scanned {relationshipResult.scanned_datasets} workspace datasets. Matches are candidates, not verified foreign keys.</span></div>}
    </div>}
  </>;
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
  const [semanticCatalog, setSemanticCatalog] = useState(null);
  const [relationshipResult, setRelationshipResult] = useState(null);
  const [discoveringRelationships, setDiscoveringRelationships] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoadingDetail(true);
    Promise.all([api.profile(dataset.id), api.semanticCatalog(dataset.id)])
      .then(([profileData, catalogData]) => {
        if (active) {
          setProfile(profileData);
          setSemanticCatalog(catalogData);
        }
      })
      .catch(err => { if (active) setError(err.message); })
      .finally(() => { if (active) setLoadingDetail(false); });
    return () => { active = false; };
  }, [dataset.id, dataset.name]);

  async function runRelationshipDiscovery() {
    setDiscoveringRelationships(true);
    setError("");
    try {
      const result = await api.discoverRelationships(dataset.id);
      setRelationshipResult(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setDiscoveringRelationships(false);
    }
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
    <div className="detail-grid workspace-stats"><div><small>ROWS IMPORTED</small><strong>{(dataset.row_count || 0).toLocaleString()}</strong></div><div><small>CONNECTOR</small><strong>{dataset.connector_type}</strong></div><div><small>DATABASE TABLE</small><strong>{dataset.table_name}</strong></div></div>
    {loadingDetail ? <div className="panel empty-state"><LoaderCircle className="spin" size={22}/>Loading dataset profile…</div> : profile && <>
      <div className="panel workspace-panel">
        <div className="table-header"><div><strong>Data profile</strong><p className="panel-subtitle">What InsightFlow detected from the imported values.</p></div><span>{profile.columns.length} columns</span></div>
        <div className="responsive-table"><table><thead><tr><th>ORIGINAL COLUMN</th><th>DATABASE COLUMN</th><th>INFERRED TYPE</th><th>NULLS</th><th>DISTINCT</th><th>SAMPLE VALUES</th></tr></thead><tbody>{profile.columns.map(column => <tr key={column.database_name}><td>{column.name}</td><td><code>{column.database_name}</code></td><td><span className="type-pill">{column.inferred_type}</span></td><td>{column.null_count}</td><td>{column.distinct_count}</td><td className="sample-values">{column.sample_values.join(", ") || "—"}</td></tr>)}</tbody></table></div>
        <div className="hint-banner">Type inference describes the values; it does not change PostgreSQL column types. Imported CSV values are still stored as text.</div>
      </div>
      <div className="panel workspace-panel type-conversion-panel">
        <div className="table-header"><div><strong>Logical data types</strong><p className="panel-subtitle">InsightFlow automatically infers how values should be interpreted. These are metadata suggestions; the original PostgreSQL table remains unchanged.</p></div><span>{profile.row_count.toLocaleString()} rows profiled</span></div>
        <div className="responsive-table"><table><thead><tr><th>COLUMN</th><th>PHYSICAL TYPE</th><th>INFERRED LOGICAL TYPE</th><th>NULLS</th></tr></thead><tbody>{profile.columns.map(column => <tr key={column.database_name}><td>{column.name}</td><td><span className="type-pill">TEXT</span></td><td><span className="type-pill">{column.inferred_type}</span></td><td>{column.null_count.toLocaleString()}</td></tr>)}</tbody></table></div>
        <div className="hint-banner">No second data table is created. InsightFlow keeps the original values once and will use validated casts in analytical SQL when numeric or date operations are required.</div>
      </div>
      {semanticCatalog && <div className="panel workspace-panel semantic-catalog-panel">
        <div className="table-header"><div><strong>Semantic Catalog</strong><p className="panel-subtitle">Business context automatically inferred by InsightFlow. This view is read-only for now.</p></div><span className="imported-status"><Check size={13}/> Generated</span></div>
        <div className="semantic-summary">
          <div><small>BUSINESS NAME</small><strong>{semanticCatalog.business_name || semanticCatalog.name}</strong></div>
          <div><small>DATASET DESCRIPTION</small><p>{semanticCatalog.description || "No dataset description available."}</p></div>
        </div>
        <div className="responsive-table"><table><thead><tr><th>DATABASE COLUMN</th><th>BUSINESS NAME</th><th>DESCRIPTION</th><th>SEMANTIC TYPE</th><th>LOGICAL TYPE</th><th>SYNONYMS</th></tr></thead><tbody>{semanticCatalog.columns.map(column => <tr key={column.database_name}><td><code>{column.database_name}</code></td><td>{column.business_name || column.name}</td><td className="semantic-description">{column.description || "—"}</td><td><span className="type-pill">{column.semantic_type || "unknown"}</span></td><td>{column.inferred_type}</td><td className="semantic-description">{column.synonyms?.length ? column.synonyms.join(", ") : "—"}</td></tr>)}</tbody></table></div>
        <div className="semantic-footer"><Sparkles size={14}/><span>AI-assisted editing is planned. No semantic metadata is changed from this screen yet.</span></div>
      </div>}
      <div className="panel workspace-panel relationship-panel">
        <div className="table-header">
          <div><strong>Relationship Discovery</strong><p className="panel-subtitle">Find likely join paths between this dataset and other imported datasets using column naming and sampled value evidence.</p></div>
          <button className="secondary-button" onClick={runRelationshipDiscovery} disabled={discoveringRelationships}>
            {discoveringRelationships ? <LoaderCircle className="spin" size={14}/> : <RefreshCw size={14}/>}
            {discoveringRelationships ? "Scanning…" : "Discover relationships"}
          </button>
        </div>
        {!relationshipResult ? <div className="relationship-empty">Run discovery to inspect possible joins. This scan does not modify your source data.</div> :
          relationshipResult.relationships.length ? <div className="responsive-table"><table><thead><tr><th>SOURCE COLUMN</th><th>RELATED DATASET</th><th>TARGET COLUMN</th><th>CONFIDENCE</th><th>VALUE COVERAGE</th><th>EVIDENCE</th></tr></thead><tbody>{relationshipResult.relationships.map((item, index) => <tr key={index}><td><code>{item.source_column}</code></td><td>{item.target_dataset_name}</td><td><code>{item.target_column}</code></td><td><span className="type-pill">{Math.round(item.confidence * 100)}%</span></td><td>{Math.round(item.overlap_ratio * 100)}%</td><td className="semantic-description">{item.evidence}</td></tr>)}</tbody></table></div> :
          <div className="relationship-empty">No likely relationships found across {relationshipResult.scanned_datasets} other imported dataset(s). This is expected if only one dataset is connected or no compatible keys exist.</div>}
        <div className="semantic-footer"><ShieldCheck size={14}/><span>Heuristic suggestions only. Confirm relationships before using them to generate production SQL.</span></div>
      </div>
      <div className="source-url"><small>ORIGINAL SOURCE</small><p>{dataset.source_url}</p></div>
    </>}
  </>;
}

function AskPage({ datasets, workspaces, onNavigate }) {
  const [workspaceId, setWorkspaceId] = useState("");
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [submittedQuestion, setSubmittedQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [phase, setPhase] = useState(0);
  const [execution, setExecution] = useState(null);
  const [executing, setExecuting] = useState(false);
  const [executionError, setExecutionError] = useState("");
  useEffect(() => {
    if (!workspaceId && workspaces.length) setWorkspaceId(workspaces[0].id);
  }, [workspaces, workspaceId]);

  async function runQuery() {
    if (!result?.sql || result.validation_status !== "passed" || executing) return;
    setExecuting(true); setExecutionError(""); setExecution(null);
    try { setExecution(await api.executeWorkspaceSQL(workspaceId, result.sql)); }
    catch (err) { setExecutionError(err.message || "Query execution failed."); }
    finally { setExecuting(false); }
  }

  async function ask() {
    if (!workspaceId || question.trim().length < 3 || busy) return;
    const prompt = question.trim();
    setBusy(true); setError(""); setResult(null); setSubmittedQuestion(prompt); setPhase(1);
    const phaseTimer = window.setTimeout(() => setPhase(2), 650);
    try {
      const draft = await api.draftWorkspaceSQL(workspaceId, prompt);
      setPhase(3);
      setResult(draft);
      setQuestion("");
    } catch (err) {
      setError(err.message || "We couldn't generate a SQL draft. Please try again.");
    } finally {
      window.clearTimeout(phaseTimer);
      setBusy(false);
    }
  }

  const examples = [
    ["Average a measure by category", "What is the average sepal length for each species?", BarChart3],
    ["Count records by category", "How many records belong to each species?", Table2],
    ["Find the largest values", "Show the 10 flowers with the largest petal width.", Activity]
  ];

  return <>
    <div className="page-heading"><div><div className="eyebrow">GEMINI-POWERED SQL DRAFTING</div><h1>Ask InsightFlow</h1><p>Ask a business question in plain English. InsightFlow turns it into a SQL draft using your workspace context.</p></div><span className="coming-pill"><Sparkles size={14}/> AI assistant · Beta</span></div>
    <div className="ask-card ask-composer">
      <div className="ask-orb"><Sparkles size={25}/></div><h2>What would you like to understand?</h2>
      <p>Choose a workspace and ask a question about its data. Only schema and semantic metadata are sent to Gemini, not your source rows.</p>
      <select className="ask-workspace-select" value={workspaceId} onChange={e => { setWorkspaceId(e.target.value); setResult(null); setError(""); }} disabled={!workspaces.length || busy}>
        <option value="">Select a workspace…</option>
        {workspaces.map(item => <option key={item.id} value={item.id}>{item.name} · {item.dataset_count} datasets</option>)}
      </select>
      <div className="ask-input"><input value={question} disabled={busy} onChange={e => setQuestion(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(); } }} placeholder="e.g. What is the average sepal length for each species?"/><button aria-label="Generate SQL draft" disabled={busy || !workspaceId || question.trim().length < 3} onClick={ask}>{busy ? <LoaderCircle className="spin" size={17}/> : <Send size={17}/>}</button></div>
      <div className="ask-composer-foot"><span><ShieldCheck size={13}/> Your source rows are not sent to Gemini</span><span>Press Enter to ask</span></div>
      {error && <div className="alert ask-error"><strong>Couldn't generate your draft.</strong><span>{error}</span><button className="secondary-button" onClick={ask} disabled={busy || !workspaceId || submittedQuestion.length < 3}>Try again</button></div>}
      {!workspaces.length && <div className="ask-note">Create a workspace and add at least one dataset before asking a question. <button onClick={() => onNavigate("workspaces")}>Open workspaces</button></div>}
    </div>

    {busy && <div className="panel generation-panel" aria-live="polite">
      <div className="generation-heading"><div className="generation-icon"><Sparkles size={18}/></div><div><strong>Generating your SQL draft</strong><p>InsightFlow is working on your question.</p></div><LoaderCircle className="spin generation-spinner" size={19}/></div>
      <div className="generation-steps">
        <div className={phase >= 1 ? "complete" : ""}><span>{phase > 1 ? <Check size={13}/> : "1"}</span><div><strong>Understanding your question</strong><small>Reading the request and workspace context</small></div></div>
        <div className={phase >= 2 ? "active" : ""}><span>{phase > 2 ? <Check size={13}/> : "2"}</span><div><strong>Generating SQL with Gemini</strong><small>Using available tables, columns and semantic metadata</small></div></div>
        <div><span>3</span><div><strong>Preparing your draft</strong><small>Formatting the generated SQL and explanation</small></div></div>
      </div>
      <div className="generation-progress"><span/></div>
    </div>}

    {result && <div className="panel sql-draft-panel ask-result">
      <div className="result-topline"><div className="result-title-icon"><Sparkles size={17}/></div><div><div className="eyebrow">INSIGHTFLOW RESPONSE</div><h2>SQL draft ready</h2><p className="panel-subtitle">Generated for: “{submittedQuestion}”</p></div><span className="draft-status"><span/> Draft ready</span></div>
      <div className="result-status-row"><span><Check size={13}/> Gemini response received</span><span><Clock3 size={13}/> Not executed</span><span><ShieldCheck size={13}/> Read-only draft</span><span>{result.validation_status === "passed" ? <Check size={13}/> : <CircleHelp size={13}/>} Validation: {result.validation_status}</span></div>
      {result.sql ? <><div className="sql-section-heading"><strong>Generated SQL</strong><button className="copy-sql-button" onClick={() => navigator.clipboard?.writeText(result.sql)}><FileSpreadsheet size={13}/> Copy SQL</button></div><pre className="sql-draft-code"><code>{result.sql}</code></pre></> : <div className="relationship-empty">Gemini could not draft a query from the available metadata.</div>}
      <div className="sql-draft-explanation"><div className="response-section-label"><Sparkles size={14}/> Explanation</div><p>{result.explanation}</p></div>
      {result.assumptions?.length > 0 && <div className="sql-draft-explanation assumptions-block"><div className="response-section-label"><CircleHelp size={14}/> Assumptions</div><ul>{result.assumptions.map((item, i) => <li key={i}>{item}</li>)}</ul></div>}
      <div className={`validation-notice ${result.validation_status === "passed" ? "validation-passed" : result.validation_status === "rejected" ? "validation-rejected" : ""}`}><ShieldCheck size={16}/><div><strong>{result.validation_status === "passed" ? "SQL validation passed" : result.validation_status === "rejected" ? "SQL validation rejected this draft" : "SQL validation not applicable"}</strong><p>{result.validation_status === "passed" ? "The query parsed as one read-only SELECT and its referenced workspace tables and columns were found. This is not a guarantee of correct business logic." : "Review the validation feedback and regenerate the draft if needed."}</p>{result.validation_errors?.length > 0 && <ul>{result.validation_errors.map((item, index) => <li key={index}>{item}</li>)}</ul>}</div></div><div className="execution-notice"><Clock3 size={16}/><div><strong>This query has not been executed</strong><p>Safe database execution, query timeouts and result limits are not implemented yet. No result rows or business conclusions are available.</p></div></div>
      <div className="result-actions"><div className="result-action-buttons"><button className="secondary-button" onClick={() => { setQuestion(submittedQuestion); setResult(null); setExecution(null); }}>Ask a follow-up</button><button className="primary-button" disabled={result.validation_status !== "passed" || executing || !result.sql} onClick={runQuery}>{executing ? <LoaderCircle className="spin" size={14}/> : <Play size={14}/>} {executing ? "Running query…" : "Run query"}</button></div><span>Model: {result.model}</span></div>{executionError && <div className="alert">{executionError}</div>}{execution && <div className="panel query-results"><div className="table-header"><div><strong>Query results</strong><p className="panel-subtitle">{execution.row_count} rows returned{execution.truncated ? ` · Showing first ${execution.max_rows}` : ""}</p></div><span className="imported-status"><Check size={13}/> Executed read-only</span></div>{execution.columns.length ? <div className="responsive-table"><table><thead><tr>{execution.columns.map(col => <th key={col}>{col}</th>)}</tr></thead><tbody>{execution.rows.map((row, index) => <tr key={index}>{execution.columns.map(col => <td key={col}>{row[col] == null ? "—" : String(row[col])}</td>)}</tr>)}</tbody></table></div> : <div className="relationship-empty">Query completed with no columns or rows.</div>}</div>
    </div>}

    {!result && !busy && <div className="section-row"><div><h2>Try asking</h2><p>Choose an example to get started with your dataset.</p></div></div>}
    {!result && !busy && <div className="example-grid">{examples.map(([label, prompt, Icon]) => <button key={label} onClick={() => setQuestion(prompt)}><Icon size={17}/><span>{label}</span><ArrowRight size={14}/></button>)}</div>}
    {!datasets.length && <div className="hint-banner">First, <button onClick={() => onNavigate("datasets")}>import a dataset</button> so InsightFlow has data to analyse.</div>}
  </>;
}

export default App;