import type { User } from "../api/auth";

// The three roles and what each one adds, mirroring backend/app/services/roles.py. The backend
// decides; these only choose what the page offers.
// admin: everything. executive: every persona shared with everyone, makes
// their own uploads public or private. user: team personas, their own and ones shared with them
export type Role = "admin" | "executive" | "user";
export const ROLES: { id: Role; label: string; name: string }[] = [
  { id: "user", label: "User", name: "a regular user" },
  { id: "executive", label: "Executive", name: "an executive" },
  { id: "admin", label: "Admin", name: "an admin" },
];

type Someone = Pick<User, "user_id" | "role"> | null | undefined;

export const isAdmin = (user: Someone) => user?.role === "admin";

// Only admins create extra personas; other accounts build one through their interviews.
export const canCreatePersonas = isAdmin;

// "an admin", "an executive", "a regular user"
export const roleName = (role: string | null) => ROLES.find(r => r.id === role)?.name ?? ROLES[0].name;

// making a document public or private: admins for any document, executives for their own uploads
export function canSetPrivacy(user: Someone, doc: { uploaded_by: string | null }) {
  return isAdmin(user) || (user?.role === "executive" && doc.uploaded_by === user.user_id);
}
