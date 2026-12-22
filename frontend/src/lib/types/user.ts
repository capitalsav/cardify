// User shapes returned by the FastAPI backend (backend module: app/schemas/user.py).

/** A user as returned by the API (backend schema `UserRead`). */
export type User = {
  id: number;
  email: string;
  is_active: boolean;
  /** ISO 8601 timestamp string (JSON has no date type); parse with `new Date(...)` if needed */
  created_at: string;
};
