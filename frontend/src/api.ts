export const API_URL = import.meta.env.VITE_API_URL || "";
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

export function errorMessage(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item: any) => {
      if (typeof item === "string") return item;
      if (item && typeof item.msg === "string") return item.msg;
      return "Invalid request";
    }).filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  if (detail && typeof detail === "object" && typeof (detail as any).message === "string") return (detail as any).message;
  if (detail && typeof detail === "object" && typeof (detail as any).msg === "string") return (detail as any).msg;
  // Never let a raw object/array reach the UI (it would render as "[object Object]").
  return fallback;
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
      detail = errorMessage(body.detail, detail);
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



export async function verifyEmail(token: string): Promise<{ message: string }> {
  return request("/api/auth/verify-email", { method: "POST", body: JSON.stringify({ token }) });
}

export async function resendVerification(email: string): Promise<{ message: string }> {
  return request("/api/auth/resend-verification", { method: "POST", body: JSON.stringify({ email }) });
}

// Self-service account deletion has been removed: users cannot delete their
// own accounts. Only an administrator can remove a user, via adminDeleteUser().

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
  is_duplicate: boolean;
  preview_kind: "image" | "video" | "audio" | "pdf" | "text" | null;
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

export type FilePreview = {
  file_id: string;
  preview_url: string;
  kind: "image" | "video" | "audio" | "pdf" | "text";
  mime_type: string;
  expires_in_seconds: number;
};

export async function authorizePreview(fileId: string): Promise<FilePreview> {
  return request(`/api/files/${encodeURIComponent(fileId)}/preview`);
}

export async function adminPreviewFile(fileId: string): Promise<FilePreview> {
  return request(`/api/admin/files/${encodeURIComponent(fileId)}/preview`);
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
      detail = errorMessage(body.detail, detail);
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
  extension: string;
  category: string;
  size_bytes: number;
  upload_status: string;
  preview_kind: "image" | "video" | "audio" | "pdf" | "text" | null;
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
    try { detail = errorMessage((await response.json()).detail, detail); } catch {}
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

export async function adminDeleteUser(userId: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/admin/users/${encodeURIComponent(userId)}`, {
    method: "DELETE",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    let detail = "User deletion failed";
    try { detail = errorMessage((await response.json()).detail, detail); } catch {}
    throw new Error(detail);
  }
}

export async function adminDeleteFile(fileId: string): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_URL}/api/admin/files/${encodeURIComponent(fileId)}`, {
    method: "DELETE",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    let detail = "Delete failed";
    try { detail = errorMessage((await response.json()).detail, detail); } catch {}
    throw new Error(detail);
  }
}
