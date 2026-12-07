export type AccountRole = "member" | "admin";

// Missing or unrecognized roles never grant administrative access.
export function accountRole(value: unknown): AccountRole {
  return value === "admin" ? "admin" : "member";
}
