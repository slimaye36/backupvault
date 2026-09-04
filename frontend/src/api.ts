const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const TOKEN_KEY = "backupvault_access_token";

export async function logout(): Promise<void> {
  const token = getToken();
  if (!token) return;
  const response = await fetch(`${API_URL}/api/auth/logout`, { method: "POST", headers: { Authorization: `Bearer ${token}` } });
  if (!response.ok && response.status !== 401) throw new Error("Logout failed");
}

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_URL}${path}`, { ...options, headers });
  if (!response.ok) {
    let detail = "Request failed";
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export type UploadAuthorization = {
  file_id: string;
  blob_name: string;
  upload_url: string;
  expires_in_seconds: number;
};

export type UploadResult = {
  file: File;
  fileId?: string;
  category?: string;
  status: "queued" | "authorizing" | "uploading" | "completed" | "failed";
  progress: number;
  error?: string;
};


export async function changePassword(current_password: string, new_password: string): Promise<void> {
  await request<void>("/api/auth/change-password", { method: "POST", body: JSON.stringify({ current_password, new_password }) });
}

export async function forgotPassword(email: string): Promise<{ message: string; reset_token?: string; reset_url?: string }> {
  return request("/api/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) });
}

export async function resetPassword(token: string, new_password: string): Promise<void> {
  await request<void>("/api/auth/reset-password", { method: "POST", body: JSON.stringify({ token, new_password }) });
}

export async function authorizeUpload(file: File): Promise<UploadAuthorization> {
  return request<UploadAuthorization>("/api/files/upload-authorization", {
    method: "POST",
    body: JSON.stringify({
      original_filename: file.name,
      size_bytes: file.size,
      mime_type: file.type || null,
    }),
  });
}

export async function uploadToAzure(
  file: File,
  authorization: UploadAuthorization,
  onProgress: (progress: number) => void,
): Promise<void> {
  await new Promise<void>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", authorization.upload_url);
    xhr.setRequestHeader("x-ms-blob-type", "BlockBlob");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) resolve();
      else reject(new Error(`Azure upload failed (${xhr.status})`));
    };
    xhr.onerror = () => reject(new Error("Network error while uploading"));
    xhr.send(file);
  });
}

export async function completeUpload(fileId: string): Promise<{ file_id: string; status: string }> {
  return request(`/api/files/${encodeURIComponent(fileId)}/upload-complete`, {
    method: "POST",
  });
}


export type StoredFile = {
  id: string;
  original_filename: string;
  extension: string;
  mime_type: string | null;
  category: string;
  size_bytes: number;
  checksum: string | null;
  upload_status: string;
  created_at: string;
  updated_at: string;
};

export async function listFiles(category?: string): Promise<{ items: StoredFile[]; total: number }> {
  const suffix = category ? `?category=${encodeURIComponent(category)}` : "";
  return request(`/api/files${suffix}`);
}

export async function authorizeDownload(fileId: string): Promise<{ download_url: string }> {
  return request(`/api/files/${encodeURIComponent(fileId)}/download`);
}

export async function deleteFile(fileId: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/files/${encodeURIComponent(fileId)}`, {
    method: "DELETE",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    let detail = "Delete failed";
    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {}
    throw new Error(detail);
  }
}


export type AdminUser = {
  id: string;
  email: string;
  role: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  last_login_at: string | null;
  file_count: number;
  storage_bytes: number;
};

export type AdminAudit = { id:number; user_id:number|null; action:string; target_user_id:number|null; target_file_id:number|null; ip_address:string|null; user_agent:string|null; details:Record<string,unknown>|null; created_at:string };

export type AdminFile = {
  id: string;
  user_id: string;
  user_email: string;
  original_filename: string;
  category: string;
  size_bytes: number;
  upload_status: string;
  created_at: string;
};

export async function listAdminUsers(): Promise<{ items: AdminUser[]; total: number }> {
  return request("/api/admin/users");
}

export async function setAdminUserStatus(userId: string, isActive: boolean): Promise<AdminUser> {
  return request(`/api/admin/users/${encodeURIComponent(userId)}/status`, {
    method: "PATCH",
    body: JSON.stringify({ is_active: isActive }),
  });
}

export async function resetAdminUserPassword(userId: string, newPassword: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/admin/users/${encodeURIComponent(userId)}/password`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ new_password: newPassword }),
  });
  if (!response.ok) {
    let detail = "Password reset failed";
    try { detail = (await response.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
}

export async function listAdminAuditLogs(): Promise<AdminAudit[]> {
  return request("/api/admin/audit-logs");
}

export async function listAdminFiles(): Promise<AdminFile[]> {
  return request("/api/admin/files");
}

export async function adminDownloadFile(fileId: string): Promise<{ download_url: string }> {
  return request(`/api/admin/files/${encodeURIComponent(fileId)}/download`);
}

export async function adminDeleteFile(fileId: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/admin/files/${encodeURIComponent(fileId)}`, {
    method: "DELETE",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    let detail = "Delete failed";
    try { detail = (await response.json()).detail || detail; } catch {}
    throw new Error(detail);
  }
}
