const API_URL =
  process.env.NEXT_PUBLIC_API_URL ??
  "http://127.0.0.1:8000";

export type User = {
  id: number;
  email: string;
  name: string;
  role: string;
  created_at: string;
};

export type Ticket = {
  id: number;
  title: string;
  description: string;
  status: string;
  priority: string;
  created_by: number | null;
  assigned_to: number | null;
  department_id: number | null;
  category_id: number | null;
  due_date: string | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  closed_at: string | null;
};

export type Department = {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
};

export type Page<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

export type Comment = {
  id: number;
  ticket_id: number;
  author_id: number | null;
  body: string;
  created_at: string;
};

export type Activity = {
  id: number;
  ticket_id: number;
  actor_id: number | null;
  field: string;
  old_value: string | null;
  new_value: string | null;
  created_at: string;
};

export type Notification = {
  id: number;
  user_id: number;
  ticket_id: number | null;
  message: string;
  read_at: string | null;
  created_at: string;
};

export type AIInsight = {
  id: number;
  ticket_id: number;
  kind: string;
  payload: Record<string, unknown>;
  confidence: number | null;
  provider: string;
  applied_at: string | null;
  applied_by: number | null;
  created_at: string;
};

export type AIStatus = {
  provider: string;
  costs_money: boolean;
};

export type VolumePoint = { date: string; count: number };

export type VolumeTrend = {
  days: number;
  points: VolumePoint[];
  total: number;
  daily_mean: number;
  daily_median: number;
  trend_percent: number | null;
};

export type Anomaly = {
  label: string;
  observed: number;
  baseline: number;
  z_score: number;
  p_value: number;
  change_percent: number | null;
  direction: string;
  summary: string;
};

export type AnomalyReport = {
  window_days: number;
  date: string;
  seasonality: {
    detected: boolean;
    strength: number;
    summary: string;
    factors: Record<string, number>;
  };
  anomalies: Anomaly[];
};

export type ForecastPoint = { date: string; expected: number };

export type Forecast = {
  history_days: number;
  horizon: number;
  method: string;
  confidence: string;
  points: ForecastPoint[];
  expected_total: number;
};

export type WeeklyMovement = {
  label: string;
  current: number;
  previous_typical: number;
  change_percent: number | null;
  z_score: number | null;
  significant: boolean;
  summary: string;
};

export type WeeklyReport = {
  week_starting: string;
  days_elapsed: number;
  comparison_weeks: number;
  movements: WeeklyMovement[];
  highlights: string[];
};

export type ResolutionSummary = {
  count: number;
  median_minutes: number | null;
  mean_minutes: number | null;
  p90_minutes: number | null;
};

export type ResolutionReport = {
  overall: ResolutionSummary;
  by_department: Record<string, ResolutionSummary>;
};

export type WorkloadReport = {
  agents: {
    user_id: number | null;
    name: string;
    role: string;
    active_tickets: number;
  }[];
  balance: {
    mean_load: number;
    max_load: number;
    min_load: number;
    spread: number;
    imbalanced: boolean;
  } | null;
};

export type TicketStats = {
  total: number;
  by_status: Record<string, number>;
  by_priority: Record<string, number>;
  overdue: number;
  unassigned: number;
  resolved_count: number;
  median_resolution_seconds: number | null;
};

export type TicketQuery = {
  search?: string;
  status?: string;
  priority?: string;
  department_id?: number;
  assigned_to?: number;
  unassigned?: string;
  created_by?: number;
  due_before?: string;
  page?: number;
  page_size?: number;
  sort_by?: string;
  order?: "asc" | "desc";
};

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);

    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      // Sends and receives the httpOnly session cookie.
      credentials: "include",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        ...options?.headers,
      },
    });
  } catch {
    throw new ApiError(0, "Unable to connect to Nexora API.");
  }

  if (!response.ok) {
    throw new ApiError(
      response.status,
      await readErrorDetail(response)
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

async function readErrorDetail(response: Response): Promise<string> {
  try {
    const body = await response.json();

    if (typeof body?.detail === "string") {
      return body.detail;
    }
  } catch {
    // Body was not JSON; fall through to the generic message.
  }

  return `Request failed with status ${response.status}.`;
}

export function register(
  name: string,
  email: string,
  password: string
): Promise<User> {
  return request<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });
}

export function login(
  email: string,
  password: string
): Promise<User> {
  return request<User>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function logout(): Promise<void> {
  return request<void>("/auth/logout", { method: "POST" });
}

export function getCurrentUser(): Promise<User> {
  return request<User>("/auth/me");
}

export function getTickets(
  query: TicketQuery = {}
): Promise<Page<Ticket>> {
  const params = new URLSearchParams();

  Object.entries(query).forEach(([key, value]) => {
    if (value !== undefined && value !== "") {
      params.set(key, String(value));
    }
  });

  const queryString = params.toString();

  return request<Page<Ticket>>(
    queryString ? `/tickets?${queryString}` : "/tickets"
  );
}

export function getNotifications(): Promise<Notification[]> {
  return request<Notification[]>("/notifications");
}

export function getUnreadCount(): Promise<{ unread: number }> {
  return request<{ unread: number }>("/notifications/unread-count");
}

export function markNotificationRead(
  id: number
): Promise<Notification> {
  return request<Notification>(`/notifications/${id}/read`, {
    method: "PATCH",
  });
}

export function markAllNotificationsRead(): Promise<{ unread: number }> {
  return request<{ unread: number }>("/notifications/read-all", {
    method: "POST",
  });
}

export function getAIStatus(): Promise<AIStatus> {
  return request<AIStatus>("/ai/status");
}

export function getInsights(ticketId: number): Promise<AIInsight[]> {
  return request<AIInsight[]>(`/ai/tickets/${ticketId}/insights`);
}

export function analyseTicket(ticketId: number): Promise<AIInsight[]> {
  return request<AIInsight[]>(`/ai/tickets/${ticketId}/analyse`, {
    method: "POST",
  });
}

export function summariseTicket(ticketId: number): Promise<AIInsight> {
  return request<AIInsight>(`/ai/tickets/${ticketId}/summary`, {
    method: "POST",
  });
}

export function suggestReply(ticketId: number): Promise<AIInsight> {
  return request<AIInsight>(`/ai/tickets/${ticketId}/suggest-reply`, {
    method: "POST",
  });
}

export function applyInsight(insightId: number): Promise<AIInsight> {
  return request<AIInsight>(`/ai/insights/${insightId}/apply`, {
    method: "POST",
  });
}

export function getTicket(id: number): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}`);
}

export function getAssignableUsers(): Promise<User[]> {
  return request<User[]>("/users/assignable");
}

export function assignTicket(
  id: number,
  assignedTo: number | null
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}/assign`, {
    method: "PATCH",
    body: JSON.stringify({ assigned_to: assignedTo }),
  });
}

export function setTicketPriority(
  id: number,
  priority: string
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}/priority`, {
    method: "PATCH",
    body: JSON.stringify({ priority }),
  });
}

export function setTicketStatus(
  id: number,
  status: string
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export function getTransitions(id: number): Promise<string[]> {
  return request<string[]>(`/tickets/${id}/transitions`);
}

export function updateTicketDetails(
  id: number,
  details: { department_id?: number | null; due_date?: string | null }
): Promise<Ticket> {
  return request<Ticket>(`/tickets/${id}`, {
    method: "PATCH",
    body: JSON.stringify(details),
  });
}

export function getComments(id: number): Promise<Comment[]> {
  return request<Comment[]>(`/tickets/${id}/comments`);
}

export function addComment(id: number, body: string): Promise<Comment> {
  return request<Comment>(`/tickets/${id}/comments`, {
    method: "POST",
    body: JSON.stringify({ body }),
  });
}

export function getActivity(id: number): Promise<Activity[]> {
  return request<Activity[]>(`/tickets/${id}/activity`);
}

export function getVolume(days = 30): Promise<VolumeTrend> {
  return request<VolumeTrend>(`/analytics/volume?days=${days}`);
}

export function getAnomalies(): Promise<AnomalyReport> {
  return request<AnomalyReport>("/analytics/anomalies");
}

export function getForecast(horizon = 7): Promise<Forecast> {
  return request<Forecast>(`/analytics/forecast?horizon=${horizon}`);
}

export function getWeekly(): Promise<WeeklyReport> {
  return request<WeeklyReport>("/analytics/weekly");
}

export function getResolution(): Promise<ResolutionReport> {
  return request<ResolutionReport>("/analytics/resolution");
}

export function getWorkload(): Promise<WorkloadReport> {
  return request<WorkloadReport>("/analytics/workload");
}

export function getStats(): Promise<TicketStats> {
  return request<TicketStats>("/stats");
}

export function getDepartments(): Promise<Department[]> {
  return request<Department[]>("/departments");
}

export function createTicket(
  title: string,
  description: string,
  departmentId?: number
): Promise<Ticket> {
  return request<Ticket>("/tickets", {
    method: "POST",
    body: JSON.stringify({
      title,
      description,
      department_id: departmentId ?? null,
    }),
  });
}
