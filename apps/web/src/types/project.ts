export type ProjectStatus = "active" | "archived" | "draft";

export type ProjectRole = "owner" | "admin" | "member" | "viewer";

export interface ProjectMember {
  id: string;
  userId: string;
  projectId: string;
  role: ProjectRole;
  user?: {
    id?: string;
    email?: string;
    firstName?: string;
    lastName?: string;
    avatarUrl?: string | null;
  };
  joinedAt: string;
}

export interface Project {
  id: string;
  name: string;
  description?: string;
  status: ProjectStatus;
  githubUrl?: string;
  ownerId: string;
  owner?: {
    id: string;
    email?: string;
    firstName?: string;
    lastName?: string;
    avatarUrl?: string | null;
  };
  members?: ProjectMember[];
  memberCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface ProjectListItem {
  id: string;
  name: string;
  description?: string;
  status: ProjectStatus;
  githubUrl?: string;
  ownerId: string;
  memberCount: number;
  owner?: {
    id?: string;
    firstName?: string;
    lastName?: string;
    avatarUrl?: string | null;
  };
  createdAt: string;
  updatedAt: string;
}

export interface CreateProjectRequest {
  name: string;
  description?: string;
  githubUrl?: string;
}

export interface UpdateProjectRequest {
  name?: string;
  description?: string;
  githubUrl?: string;
  status?: ProjectStatus;
}

export interface InviteMemberRequest {
  email: string;
  role: ProjectRole;
}

export interface UpdateMemberRoleRequest {
  role: ProjectRole;
}
