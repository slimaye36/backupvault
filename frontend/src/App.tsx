import { useEffect, useMemo, useState } from "react";
import "./styles.css";
import {
  adminDeleteFile,
  adminDownloadFile,
  adminPreviewFile,
  authorizeDownload,
  authorizePreview,
  authorizeUpload,
  completeUpload,
  deleteFile,
  getToken,
  logout as apiLogout, changePassword, forgotPassword, resetPassword, verifyEmail, resendVerification,
  listAdminFiles, listAdminAuditLogs,
  listAdminUsers,
  listFiles,
  resetAdminUserPassword, adminDeleteUser,
  setAdminUserStatus,
  uploadToAzure,
  API_URL, errorMessage,
  type AdminFile,
  type AdminUser,
  type FilePreview,
  type StoredFile,
  type UploadResult,
} from "./api";

const TOKEN_KEY = "backupvault_access_token";

type User = {
  id: string;
  email: string;
  role: "USER" | "ADMIN";
  is_active: boolean;
};

const categories = [
  ["all", "All files"], ["photos", "Photos"], ["videos", "Videos"],
  ["documents", "Documents"], ["archives", "Archives"], ["apks", "APKs"],
  ["audio", "Audio"], ["other", "Other"],
] as const;

// "duplicates" is a client-side-only filter (not a real backend category):
// it shows every file the server flagged as sharing a name+size (or checksum)
// with another completed upload, so the user can review and clean them up.
const DUPLICATES_FILTER = "duplicates";

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  for (const unit of units) {
    if (value < 1024 || unit === "GB") return `${value.toFixed(value >= 10 ? 0 : 1)} ${unit}`;
    value /= 1024;
  }
  return `${bytes} B`;
}
function formatDate(value: string | null) { return value ? new Date(value).toLocaleString() : "Never"; }

function Login({ onLogin }: { onLogin: (token: string) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState(""); const [password, setPassword] = useState("");
  const [error, setError] = useState(""); const [busy, setBusy] = useState(false);
  const [verificationSent, setVerificationSent] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault(); setError(""); setVerificationSent(false); setBusy(true);
    try {
      const response = await fetch(`${API_URL}/api/auth/${mode}`, {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({ email, password }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(errorMessage(body.detail, "Authentication failed"));
      if (mode === "register") { setMode("login"); setPassword(""); setError("Account created. Check your email and verify your address before signing in."); return; }
      localStorage.setItem(TOKEN_KEY, body.access_token); onLogin(body.access_token);
    } catch (e) { setError(e instanceof Error ? e.message : "Authentication failed"); }
    finally { setBusy(false); }
  }

  async function resend() {
    setBusy(true); setError("");
    try { const result = await resendVerification(email); setError(result.message); setVerificationSent(true); }
    catch (e) { setError(e instanceof Error ? e.message : "Unable to send verification email"); }
    finally { setBusy(false); }
  }

  return <main className="auth-shell"><section className="auth-card">
    <div className="brand-mark">B</div><h1>BackupVault</h1><p className="muted">Your private backup vault.</p>
    <form onSubmit={submit}>
      <label>Email<input type="email" value={email} onChange={e=>setEmail(e.target.value)} required /></label>
      <label>Password<input type="password" value={password} onChange={e=>setPassword(e.target.value)} required minLength={8} /></label>
      {error && <div className={verificationSent ? "success" : "error"}>{error}</div>}
      <button disabled={busy}>{busy ? "Please wait…" : mode === "login" ? "Sign in" : "Create account"}</button>
    </form>
    <button className="link-button" onClick={()=>{setMode(mode==="login"?"register":"login");setError("");setVerificationSent(false)}}>
      {mode==="login" ? "Create a new account" : "Already have an account? Sign in"}
    </button>
    {mode === "login" && <button className="link-button" disabled={busy || !email.trim()} title={!email.trim() ? "Enter your email above first" : undefined} onClick={async()=>{
      setError("");
      const normalizedEmail = email.trim();
      if (!normalizedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(normalizedEmail)) {
        setError("Please enter a valid email address first.");
        return;
      }
      setBusy(true);
      try {
        const r=await forgotPassword(normalizedEmail);
        setError(r.reset_url ? `Development reset link: ${r.reset_url}` : r.message);
      } catch(e) {
        setError(e instanceof Error?e.message:"Unable to request reset");
      } finally {
        setBusy(false);
      }
    }}>Forgot password?</button>}
    {mode === "login" && error === "Email address is not verified" && <button className="link-button" disabled={busy || !email} onClick={resend}>Resend verification email</button>}
  </section></main>;
}

function UploadPanel({ onDone }: { onDone: () => Promise<void> }) {
  const [uploads, setUploads] = useState<UploadResult[]>([]);
  const [dragging, setDragging] = useState(false);
  async function processFiles(selected: FileList | File[]) {
    const newItems: UploadResult[] = Array.from(selected).map(file => ({
      file,
      status: "queued",
      progress: 0,
    }));
    setUploads(prev=>[...newItems,...prev]);
    await Promise.all(newItems.map(async item=>{
      try {
        item.status="authorizing"; setUploads(prev=>[...prev]);
        const auth=await authorizeUpload(item.file); item.fileId=auth.file_id;
        item.category=auth.blob_name.split("/")[1]; item.status="uploading"; setUploads(prev=>[...prev]);
        await uploadToAzure(item.file,auth,p=>{item.progress=p;setUploads(prev=>[...prev])});
        await completeUpload(auth.file_id); item.status="completed"; item.progress=100; setUploads(prev=>[...prev]);
      } catch(e) { item.status="failed"; item.error=e instanceof Error?e.message:"Upload failed"; setUploads(prev=>[...prev]); }
    }));
    await onDone();
  }
  return <section>
    <label className={`dropzone ${dragging?"dragging":""}`}
      onDragOver={e=>{e.preventDefault();setDragging(true)}} onDragLeave={()=>setDragging(false)}
      onDrop={e=>{e.preventDefault();setDragging(false);if(e.dataTransfer.files.length)processFiles(e.dataTransfer.files)}}>
      <input type="file" multiple onChange={e=>{if(e.target.files?.length)processFiles(e.target.files);e.target.value=""}} />
      <div className="upload-icon">↑</div><h2>Drop files here</h2><p>or click to choose multiple files</p><small>Maximum individual file size: 5 GB</small>
    </label>
    {uploads.length>0 && <section className="upload-list"><div className="section-heading"><h2>Recent uploads</h2><span>{uploads.length}</span></div>
      {uploads.map((item,index)=><article className="file-row" key={`${item.file.name}-${index}`}>
        <div className="file-icon">{item.file.name.split(".").pop()?.slice(0,4).toUpperCase()||"FILE"}</div>
        <div className="file-main"><div className="file-title">{item.file.name}</div><div className="file-meta">{formatBytes(item.file.size)}{item.category&&<> · {item.category}</>}</div>
        {item.status==="uploading"&&<div className="progress"><span style={{width:`${item.progress}%`}} /></div>}{item.error&&<div className="error-text">{item.error}</div>}</div>
        <div className={`status ${item.status}`}>{item.status==="queued"?"Queued":item.status==="authorizing"?"Preparing…":item.status==="uploading"?`${item.progress}%`:item.status==="completed"?"Complete":"Failed"}</div>
      </article>)}
    </section>}
  </section>;
}

function SecurityPanel({user,onLogout}:{user:User;onLogout:()=>void}) {
  const [open,setOpen]=useState(false); const [current,setCurrent]=useState(""); const [next,setNext]=useState(""); const [message,setMessage]=useState(""); const [busy,setBusy]=useState(false);
  async function submit(e:React.FormEvent){e.preventDefault();setBusy(true);setMessage("");try{await changePassword(current,next);setCurrent("");setNext("");setMessage("Password changed. You have been signed out for security.");setTimeout(onLogout,700)}catch(e){setMessage(e instanceof Error?e.message:"Password change failed")}finally{setBusy(false)}}
  // Accounts can only be removed by an administrator (see AdminDashboard),
  // so no self-service "Delete account" action is offered here.
  return <section className="security-panel"><div className="section-heading"><div><h2>Account security</h2><p className="muted">Signed in as {user.email}</p></div><button className="secondary" onClick={()=>setOpen(!open)}>{open?"Close":"Change password"}</button></div>
    {open&&<form className="security-form" onSubmit={submit}><label>Current password<input type="password" value={current} onChange={e=>setCurrent(e.target.value)} required /></label><label>New password<input type="password" value={next} onChange={e=>setNext(e.target.value)} minLength={8} required /></label><button disabled={busy}>{busy?"Changing…":"Change password"}</button>{message&&<div className={message.startsWith("Password changed")?"success":"error"}>{message}</div>}</form>}
  </section>;
}

function UserDashboard({user,onLogout}:{user:User;onLogout:()=>void}) {
  const [files,setFiles]=useState<StoredFile[]>([]); const [category,setCategory]=useState("all");
  const [loading,setLoading]=useState(true); const [error,setError]=useState("");
  const [preview,setPreview]=useState<{data:FilePreview;filename:string}|null>(null);
  // Fetch by category as usual, but for the "duplicates" filter we always pull
  // every file (category undefined) and filter client-side by is_duplicate.
  async function refresh(){setLoading(true);setError("");try{const backendCategory=category==="all"||category===DUPLICATES_FILTER?undefined:category;setFiles((await listFiles(backendCategory)).items)}catch(e){setError(e instanceof Error?e.message:"Unable to load files")}finally{setLoading(false)}}
  useEffect(()=>{refresh()},[category]);
  async function download(f:StoredFile){try{window.open((await authorizeDownload(f.id)).download_url,"_blank","noopener,noreferrer")}catch(e){setError(e instanceof Error?e.message:"Download failed")}}
  async function openPreview(f:StoredFile){try{const data=await authorizePreview(f.id);setPreview({data,filename:f.original_filename})}catch(e){setError(e instanceof Error?e.message:"Preview failed")}}
  async function remove(f:StoredFile){if(!window.confirm(`Delete "${f.original_filename}"? This cannot be undone.`))return;try{await deleteFile(f.id);setFiles(p=>p.filter(x=>x.id!==f.id))}catch(e){setError(e instanceof Error?e.message:"Delete failed")}}
  const visibleFiles=useMemo(()=>category===DUPLICATES_FILTER?files.filter(f=>f.is_duplicate):files,[files,category]);
  const duplicateCount=useMemo(()=>files.filter(f=>f.is_duplicate).length,[files]);
  const storage=useMemo(()=>files.reduce((s,f)=>s+f.size_bytes,0),[files]);
  return <main className="app-shell"><Header user={user} onLogout={onLogout}/><section className="content">
    <div className="welcome"><div><h1>Backup dashboard</h1><p className="muted">Your files, stored privately in your vault.</p></div><div className="stats"><span>{files.length} files</span><span>{formatBytes(storage)}</span></div></div>
    <SecurityPanel user={user} onLogout={onLogout}/>
    <UploadPanel onDone={refresh}/>
    <div className="section-heading file-browser-heading"><div><h2>My files</h2><p className="muted">Only your completed uploads are shown.</p></div><button className="secondary" onClick={refresh}>Refresh</button></div>
    <nav className="category-tabs">{categories.map(([k,l])=><button className={category===k?"active":""} key={k} onClick={()=>setCategory(k)}>{l}</button>)}
      <button className={`${category===DUPLICATES_FILTER?"active":""} duplicates-tab`} onClick={()=>setCategory(DUPLICATES_FILTER)}>Duplicates{duplicateCount>0&&<span className="dup-count">{duplicateCount}</span>}</button>
    </nav>
    {error&&<div className="error">{error}</div>}
    {loading?<div className="empty">Loading files…</div>:visibleFiles.length===0?<div className="empty">{category===DUPLICATES_FILTER?"No duplicate files found.":"No files in this category yet."}</div>:
      <section className="stored-files">{visibleFiles.map(f=><article className="stored-file" key={f.id}><div className="file-icon">{f.extension.replace(".","").slice(0,4).toUpperCase()||"FILE"}</div>
        <div className="file-main"><div className="file-title">{f.original_filename}</div><div className="file-meta">{formatBytes(f.size_bytes)} · {f.category} · {formatDate(f.created_at)}{f.is_duplicate&&<span className="dup-badge">Duplicate</span>}</div></div>
        <div className="file-actions">{f.preview_kind&&<button className="secondary" onClick={()=>openPreview(f)}>Preview</button>}<button className="secondary" onClick={()=>download(f)}>Download</button><button className="danger" onClick={()=>remove(f)}>Delete</button></div>
      </article>)}</section>}
  </section>
  {preview&&<PreviewModal preview={preview.data} filename={preview.filename} onClose={()=>setPreview(null)}/>}
  </main>;
}

function Header({user,onLogout}:{user:User;onLogout:()=>void}) {
  return <header className="topbar"><div><strong>BackupVault</strong><span className="topbar-sub">{user.role==="ADMIN"?"Administrator":"Personal backup"}</span></div>
    <div className="user-area"><span>{user.email}</span>{user.role==="ADMIN"&&<span className="admin-badge">ADMIN</span>}<button className="secondary" onClick={onLogout}>Log out</button></div></header>;
}

function PreviewModal({preview,filename,onClose}:{preview:FilePreview;filename:string;onClose:()=>void}) {
  useEffect(()=>{
    const onKey=(e:KeyboardEvent)=>{if(e.key==="Escape")onClose()};
    window.addEventListener("keydown",onKey);
    return ()=>window.removeEventListener("keydown",onKey);
  },[onClose]);
  return <div className="preview-overlay" onClick={onClose}>
    <div className="preview-modal" onClick={e=>e.stopPropagation()}>
      <div className="preview-modal-header"><strong>{filename}</strong><button className="secondary" onClick={onClose}>Close</button></div>
      <div className="preview-modal-body">
        {preview.kind==="image" && <img src={preview.preview_url} alt={filename} />}
        {preview.kind==="video" && <video src={preview.preview_url} controls autoPlay />}
        {preview.kind==="audio" && <audio src={preview.preview_url} controls autoPlay />}
        {(preview.kind==="pdf" || preview.kind==="text") && <iframe src={preview.preview_url} title={filename} />}
      </div>
    </div>
  </div>;
}

function AdminDashboard({user,onLogout}:{user:User;onLogout:()=>void}) {
  const [users,setUsers]=useState<AdminUser[]>([]); const [files,setFiles]=useState<AdminFile[]>([]);
  const [loading,setLoading]=useState(true); const [error,setError]=useState(""); const [tab,setTab]=useState<"users"|"files"|"audit">("users"); const [audit,setAudit]=useState<any[]>([]);
  const [preview,setPreview]=useState<{data:FilePreview;filename:string}|null>(null);
  const refresh=async()=>{setLoading(true);setError("");try{const [u,f,a]=await Promise.all([listAdminUsers(),listAdminFiles(),listAdminAuditLogs()]);setUsers(u.items);setFiles(f);setAudit(a)}catch(e){setError(e instanceof Error?e.message:"Unable to load admin data")}finally{setLoading(false)}};
  useEffect(()=>{refresh()},[]);
  const totalStorage=users.reduce((s,u)=>s+u.storage_bytes,0);
  async function toggle(u:AdminUser){try{const updated=await setAdminUserStatus(u.id,!u.is_active);setUsers(p=>p.map(x=>x.id===u.id?updated:x))}catch(e){setError(e instanceof Error?e.message:"Status update failed")}}
  async function reset(u:AdminUser){const password=window.prompt(`Enter a new password for ${u.email}:`);if(!password)return;if(password.length<8){setError("Password must be at least 8 characters");return}try{await resetAdminUserPassword(u.id,password);alert("Password reset successfully.")}catch(e){setError(e instanceof Error?e.message:"Password reset failed")}}
  async function download(f:AdminFile){try{window.open((await adminDownloadFile(f.id)).download_url,"_blank","noopener,noreferrer")}catch(e){setError(e instanceof Error?e.message:"Download failed")}}
  async function openPreview(f:AdminFile){try{const data=await adminPreviewFile(f.id);setPreview({data,filename:f.original_filename})}catch(e){setError(e instanceof Error?e.message:"Preview failed")}}
  async function removeUser(u:AdminUser){if(!window.confirm(`Delete ${u.email} and all of their stored files? This cannot be undone.`))return;try{await adminDeleteUser(u.id);setUsers(prev=>prev.filter(x=>x.id!==u.id));alert("User deleted successfully.")}catch(e){setError(e instanceof Error?e.message:"User deletion failed")}}
  async function remove(f:AdminFile){if(!window.confirm(`Delete "${f.original_filename}" for ${f.user_email}?`))return;try{await adminDeleteFile(f.id);setFiles(p=>p.filter(x=>x.id!==f.id));setUsers(p=>p.map(u=>u.id===f.user_id?{...u,file_count:Math.max(0,u.file_count-1),storage_bytes:Math.max(0,u.storage_bytes-f.size_bytes)}:u))}catch(e){setError(e instanceof Error?e.message:"Delete failed")}}
  return <main className="app-shell"><Header user={user} onLogout={onLogout}/><section className="content">
    <div className="welcome"><div><h1>Admin dashboard</h1><p className="muted">Manage BackupVault users and stored files.</p></div><button className="secondary" onClick={refresh}>Refresh</button></div>
    <SecurityPanel user={user} onLogout={onLogout}/>
    <div className="admin-stats"><div><span>Users</span><strong>{users.length}</strong></div><div><span>Files</span><strong>{files.filter(f=>f.upload_status==="completed").length}</strong></div><div><span>Stored data</span><strong>{formatBytes(totalStorage)}</strong></div></div>
    {error&&<div className="error">{error}</div>}
    <nav className="admin-tabs"><button className={tab==="users"?"active":""} onClick={()=>setTab("users")}>Users</button><button className={tab==="files"?"active":""} onClick={()=>setTab("files")}>All files</button><button className={tab==="audit"?"active":""} onClick={()=>setTab("audit")}>Audit log</button></nav>
    {loading?<div className="empty">Loading admin data…</div>:tab==="users"?
      <section className="admin-table"><div className="table-row table-head"><span>User</span><span>Status</span><span>Files</span><span>Storage</span><span>Actions</span></div>
      {users.map(u=>{const isSelf=String(u.id)===String(user.id);return <div className="table-row" key={u.id}><span><strong>{u.email}</strong><small>{u.role} · Joined {formatDate(u.created_at)}</small></span><span><span className={`state ${u.is_active?"enabled":"disabled"}`}>{u.is_active?"Active":"Disabled"}</span></span><span>{u.file_count}</span><span>{formatBytes(u.storage_bytes)}</span><span className="row-actions"><button className="secondary" onClick={()=>reset(u)}>Reset password</button>{!isSelf&&<><button className={u.is_active?"danger":"secondary"} onClick={()=>toggle(u)}>{u.is_active?"Disable":"Enable"}</button><button className="danger" onClick={()=>removeUser(u)}>Delete</button></>}</span></div>})}</section>
      : tab === "files" ? <section className="admin-table"><div className="table-row table-head"><span>File</span><span>User</span><span>Category</span><span>Size</span><span>Actions</span></div>
      {files.map(f=><div className="table-row" key={f.id}><span><strong>{f.original_filename}</strong><small>{formatDate(f.created_at)} · {f.upload_status}</small></span><span>{f.user_email}</span><span>{f.category}</span><span>{formatBytes(f.size_bytes)}</span><span className="row-actions">{f.preview_kind&&<button className="secondary" onClick={()=>openPreview(f)}>Preview</button>}<button className="secondary" onClick={()=>download(f)}>Download</button><button className="danger" onClick={()=>remove(f)}>Delete</button></span></div>)}</section>
      : <section className="admin-table"><div className="table-row table-head"><span>Time</span><span>Action</span><span>User</span><span>Target</span><span>IP</span></div>
      {audit.map(a=><div className="table-row" key={a.id}><span>{formatDate(a.created_at)}</span><span><strong>{a.action}</strong></span><span>{a.user_id ?? "—"}</span><span>{a.target_file_id ? `File #${a.target_file_id}` : a.target_user_id ? `User #${a.target_user_id}` : "—"}</span><span>{a.ip_address || "—"}</span></div>)}</section>}
  </section>
  {preview&&<PreviewModal preview={preview.data} filename={preview.filename} onClose={()=>setPreview(null)}/>}
  </main>;
}

function VerifyEmailPage() {
  const token=new URLSearchParams(window.location.search).get("token")||""; const [message,setMessage]=useState(""); const [busy,setBusy]=useState(false);
  useEffect(()=>{ if(!token)return; setBusy(true); verifyEmail(token).then(r=>setMessage(r.message)).catch(e=>setMessage(e instanceof Error?e.message:"Email verification failed")).finally(()=>setBusy(false)); },[token]);
  return <main className="auth-shell"><section className="auth-card"><div className="brand-mark">B</div><h1>Verify email</h1>{busy?<p>Verifying your email address…</p>:<><div className={message.includes("successfully")?"success":"error"}>{message || "Verification token is missing."}</div><button onClick={()=>window.location.href="/"}>Continue to BackupVault</button></>}</section></main>;
}

function ResetPasswordPage() {
  const token=new URLSearchParams(window.location.search).get("token")||""; const [password,setPassword]=useState(""); const [message,setMessage]=useState(""); const [busy,setBusy]=useState(false);
  async function submit(e:React.FormEvent){e.preventDefault();setBusy(true);setMessage("");try{await resetPassword(token,password);window.history.replaceState({},"",window.location.pathname);setMessage("Password reset successfully. You can now sign in.");}catch(e){setMessage(e instanceof Error?e.message:"Password reset failed")}finally{setBusy(false)}}
  return <main className="auth-shell"><section className="auth-card"><div className="brand-mark">B</div><h1>Reset password</h1><form onSubmit={submit}><label>New password<input type="password" minLength={8} value={password} onChange={e=>setPassword(e.target.value)} required /></label><button disabled={!token||busy}>{busy?"Resetting…":"Reset password"}</button>{message&&<div className={message.startsWith("Password reset successfully")?"success":"error"}>{message}</div>}</form></section></main>;
}

function SplashScreen() {
  // Shown only while we still have a token and are verifying the session,
  // so a returning user never sees a flash of the login screen on reload.
  return <main className="auth-shell"><section className="auth-card"><div className="brand-mark">B</div><h1>BackupVault</h1><p className="muted">Loading your vault…</p></section></main>;
}

function AuthenticatedApp() {
  const initialToken = getToken();
  const [token,setToken]=useState<string|null>(initialToken); const [user,setUser]=useState<User|null>(null);
  // While there's a token on disk but we haven't confirmed it yet, we're
  // "checking" — this is what prevents the login-screen flash on reload.
  const [checking,setChecking]=useState<boolean>(!!initialToken);
  useEffect(()=>{
    if(!token){setChecking(false);return}
    setChecking(true);
    fetch(`${API_URL}/api/auth/me`,{headers:{Authorization:`Bearer ${token}`}})
      .then(async r=>{if(!r.ok)throw new Error("Session expired");return r.json()})
      .then(u=>{setUser(u);setChecking(false)})
      .catch(()=>{localStorage.removeItem(TOKEN_KEY);setToken(null);setUser(null);setChecking(false)});
  },[token]);
  async function logout(){try{await apiLogout()}catch{} finally{localStorage.removeItem(TOKEN_KEY);setToken(null);setUser(null)}}
  if(checking)return <SplashScreen/>;
  if(!token||!user)return <Login onLogin={setToken}/>;
  return user.role==="ADMIN"?<AdminDashboard user={user} onLogout={logout}/>:<UserDashboard user={user} onLogout={logout}/>;
}

export default function App() {
  return window.location.pathname === "/reset-password" ? <ResetPasswordPage /> : window.location.pathname === "/verify-email" ? <VerifyEmailPage /> : <AuthenticatedApp />;
}
