import { requestJson } from "./client";

export interface User {
  user_id: string;
  email: string;
  name: string | null;
  role: string | null;
  date_created: string;
  // their own employee profile (made by their first upload or interview), from /api/users/me
  employee_id?: number | null;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export const registerUser = (data: { email: string; password: string; name: string }) =>
  requestJson<User>("/api/auth/register", { body: data });

export const loginUser = (data: { email: string; password: string }) =>
  requestJson<TokenResponse>("/api/auth/login", { body: data });

export const fetchCurrentUser = (token: string) =>
  requestJson<User>("/api/users/me", { token });
