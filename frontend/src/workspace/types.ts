export type Plan = "free" | "premium" | "enterprise";
export type WorkspaceRole = "owner" | "operator" | "superuser";

export interface WorkspaceService { environment: string; service: string; first_seen_at: string }

export interface CurrentWorkspace {
  schema_version: "workspace.v1";
  slug: string; name: string; plan: Plan;
  service_limit: number | null; service_count: number; services: WorkspaceService[];
  environments: string[]; default_environment: string | null; is_demo: boolean; role: WorkspaceRole;
}

/** The caller's plan: the highest plan among the projects they own. A null limit means no limit. */
export interface AccountSummary { plan: Plan; project_count: number; project_limit: number | null }

export interface WorkspaceSummary { slug: string; name: string; plan: Plan; service_limit: number | null; service_count: number; role: WorkspaceRole }

export interface ProjectResetResult extends CurrentWorkspace { revoked_keys: number; cleared_services: number }

export interface IngestionKey {
  id: string; prefix: string; label: string; created_at: string;
  last_used_at: string | null; revoked_at: string | null; active: boolean;
}
