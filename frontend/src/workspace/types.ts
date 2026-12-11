export type Plan = "free" | "premium" | "enterprise";
export type WorkspaceRole = "owner" | "admin" | "operator" | "viewer" | "superuser";
export type MemberRole = Exclude<WorkspaceRole, "superuser">;
/** Rights the server grants the caller in the selected project (spec workspace-roles-and-audit). */
export type WorkspaceAction =
  | "incident.change_status" | "incident.request_analysis" | "key.manage" | "member.manage"
  | "workspace.rename" | "workspace.reset" | "audit.read" | "audit.export" | "audit.set_retention"
  | "service_map.manage" | "notifications.manage" | "sso.manage";

export interface WorkspaceService { environment: string; service: string; first_seen_at: string }

export interface CurrentWorkspace {
  schema_version: "workspace.v1";
  slug: string; name: string; plan: Plan;
  service_limit: number | null; service_count: number; services: WorkspaceService[];
  environments: string[]; default_environment: string | null; is_demo: boolean; role: WorkspaceRole;
  /** Absent from older servers; treat as no extra rights. */
  permissions?: WorkspaceAction[]; audit_retention_days?: number;
}

export interface Member { id: number; username: string; email: string; name: string; role: MemberRole; joined_at: string; is_self: boolean }
export interface Invitation { id: string; role: MemberRole; created_at: string; expires_at: string; state: "open" | "accepted" | "revoked" | "expired" }
export interface AuditEntry {
  id: string; occurred_at: string; actor: string | null; action: string;
  target_type: string; target_id: string; correlation_id: string; summary: Record<string, string | number | boolean | null>;
}
export interface AuditPage { page: number; page_size: number; has_next: boolean; results: AuditEntry[] }

/** The caller's plan: the highest plan among the projects they own. A null limit means no limit. */
export interface AccountSummary { plan: Plan; project_count: number; project_limit: number | null }

export interface WorkspaceSummary { slug: string; name: string; plan: Plan; service_limit: number | null; service_count: number; role: WorkspaceRole }

export interface ProjectResetResult extends CurrentWorkspace { revoked_keys: number; cleared_services: number }

export interface IngestionKey {
  id: string; prefix: string; label: string; created_at: string;
  last_used_at: string | null; revoked_at: string | null; active: boolean;
}

export interface ServiceMapEntry { service: string; description: string; depends_on: string[] }
