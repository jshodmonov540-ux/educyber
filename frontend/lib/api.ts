export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  role: "student" | "instructor" | "admin";
  is_verified: boolean;
  avatar_url?: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
}

export interface MessageResponse {
  success: boolean;
  message: string;
}

export interface HealthStatus {
  success: boolean;
  status: string;
  version: string;
  environment: string;
  dependencies: {
    database: { status: string; message?: string };
    redis: { status: string; message?: string };
  };
}

// ============================================================================
// Phase 3: Dashboard Interfaces
// ============================================================================

export interface StudentOverviewStats {
  enrolled_courses_count: number;
  completed_lessons_count: number;
  active_labs_count: number;
  overall_progress_percentage: number;
  level: string;
  xp: number;
  next_level_xp: number;
  streak_days: number;
  certificates_count: number;
}

export interface StudentCourseItem {
  id: string;
  slug: string;
  title: string;
  description: string;
  cover_image_url?: string | null;
  category: string;
  difficulty: string;
  total_lessons: number;
  completed_lessons: number;
  progress_percentage: number;
  status: string;
  enrolled_at: string;
}

export interface ContinueLearningItem {
  course_id: string;
  course_slug: string;
  course_title: string;
  lesson_id: string;
  lesson_slug: string;
  lesson_title: string;
  lesson_type: string;
  duration_minutes: number;
  course_progress_percentage: number;
  last_accessed_at: string;
}

export interface RoadmapStageItem {
  id: string;
  title: string;
  description?: string | null;
  order_index: number;
}

export interface RoadmapItem {
  id: string;
  slug: string;
  title: string;
  description: string;
  icon?: string | null;
  current_stage?: string | null;
  progress_percentage: number;
  stages: RoadmapStageItem[];
}

export interface LabSessionItem {
  id: string;
  lab_id: string;
  lab_slug: string;
  lab_title: string;
  lab_type: string;
  difficulty: string;
  status: string;
  ip_address?: string | null;
  port?: number | null;
  expires_at: string;
  created_at: string;
}

export interface UpcomingClassItem {
  id: string;
  title: string;
  description?: string | null;
  instructor_name: string;
  scheduled_at: string;
  duration_minutes: number;
  is_live: boolean;
  meeting_url?: string | null;
}

export interface AchievementItem {
  id: string;
  badge_code: string;
  title: string;
  description: string;
  icon?: string | null;
  unlocked_at: string;
}

export interface ActivityItem {
  id: string;
  activity_type: string;
  title: string;
  description?: string | null;
  metadata_json?: Record<string, any> | null;
  created_at: string;
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  notification_type: string;
  is_read: boolean;
  created_at: string;
}

export interface StudentDashboardResponse {
  user_id: string;
  full_name: string;
  email: string;
  role: string;
  overview: StudentOverviewStats;
  continue_learning?: ContinueLearningItem | null;
  courses: StudentCourseItem[];
  roadmaps: RoadmapItem[];
  active_labs: LabSessionItem[];
  upcoming_classes: UpcomingClassItem[];
  achievements: AchievementItem[];
  recent_activity: ActivityItem[];
  notifications: NotificationItem[];
}

export interface AdminOverviewMetrics {
  total_students: number;
  active_students: number;
  total_courses: number;
  published_courses: number;
  total_lessons: number;
  active_lab_sessions: number;
}

export interface CourseEnrollmentStat {
  course_id: string;
  course_title: string;
  slug: string;
  category: string;
  enrollments_count: number;
  completions_count: number;
}

export interface RecentStudentRegistration {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export interface StudentActivityFeedItem {
  id: string;
  user_id: string;
  user_name: string;
  user_email: string;
  activity_type: string;
  title: string;
  created_at: string;
}

export interface PlatformHealthStatus {
  status: string;
  database_connected: boolean;
  redis_connected: boolean;
  celery_status: string;
  active_workers: number;
  timestamp: string;
}

export interface AdminDashboardResponse {
  metrics: AdminOverviewMetrics;
  enrollment_stats: CourseEnrollmentStat[];
  recent_registrations: RecentStudentRegistration[];
  recent_activities: StudentActivityFeedItem[];
  platform_health: PlatformHealthStatus;
}

// ============================================================================
// Core API Calls
// ============================================================================

export async function fetchHealth(): Promise<HealthStatus> {
  try {
    const res = await fetch(`${API_BASE_URL}/api/v1/health`, {
      cache: "no-store",
    });
    return await res.json();
  } catch (error) {
    return {
      success: false,
      status: "unreachable",
      version: "1.0.0",
      environment: "unknown",
      dependencies: {
        database: { status: "unknown", message: "Cannot reach backend" },
        redis: { status: "unknown", message: "Cannot reach backend" },
      },
    };
  }
}

export async function registerApi(payload: {
  email: string;
  full_name: string;
  password: string;
}): Promise<UserProfile> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Ro'yxatdan o'tishda xatolik yuz berdi");
  }
  return data;
}

export async function loginApi(payload: {
  email: string;
  password: string;
}): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include", // Send & receive HttpOnly cookies
    body: JSON.stringify(payload),
  });

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kirishda xatolik yuz berdi");
  }
  return data;
}

export async function refreshTokenApi(): Promise<TokenResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
    method: "POST",
    credentials: "include",
  });

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Sessiyani yangilab bo'lmadi");
  }
  return data;
}

export async function logoutApi(): Promise<void> {
  try {
    await fetch(`${API_BASE_URL}/api/v1/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  } catch (e) {
    // Ignore error on logout
  }
}

export async function fetchMeApi(accessToken: string): Promise<UserProfile> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Profilni yuklab bo'lmadi");
  }
  return data;
}

export async function forgotPasswordApi(email: string): Promise<MessageResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/forgot-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "So'rov yuborishda xatolik yuz berdi");
  }
  return data;
}

export async function resetPasswordApi(payload: {
  token: string;
  new_password: string;
}): Promise<MessageResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/reset-password`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Parolni tiklashda xatolik yuz berdi");
  }
  return data;
}

export async function sendVerificationApi(email?: string): Promise<MessageResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/send-verification`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kodni yuborishda xatolik yuz berdi");
  }
  return data;
}

export async function verifyEmailApi(payload: {
  code: string;
  email?: string;
}): Promise<MessageResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/verify-email`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Emailni tasdiqlashda xatolik yuz berdi");
  }
  return data;
}

// ============================================================================
// Phase 3 Dashboard API Calls
// ============================================================================

export async function fetchStudentDashboard(accessToken: string): Promise<StudentDashboardResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/dashboard/student`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Student panelini yuklab bo'lmadi");
  }
  return data;
}

export async function fetchAdminDashboard(accessToken: string): Promise<AdminDashboardResponse> {
  const res = await fetch(`${API_BASE_URL}/api/v1/dashboard/admin/overview`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Admin panelini yuklab bo'lmadi");
  }
  return data;
}

export async function fetchAdminStatistics(accessToken: string): Promise<CourseEnrollmentStat[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/dashboard/admin/statistics`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Statistikani yuklab bo'lmadi");
  }
  return data;
}

export async function fetchAdminRecentActivity(accessToken: string, limit = 15): Promise<{
  recent_registrations: RecentStudentRegistration[];
  recent_activities: StudentActivityFeedItem[];
}> {
  const res = await fetch(`${API_BASE_URL}/api/v1/dashboard/admin/recent-activity?limit=${limit}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Harakatlar tarixini yuklab bo'lmadi");
  }
  return data;
}

/**
 * Enhanced fetch wrapper with automatic 401 interception & silent token refresh.
 */
export async function fetchWithAuth(
  url: string,
  options: RequestInit = {},
  currentAccessToken: string | null,
  onTokenRefreshed?: (newToken: string) => void
): Promise<Response> {
  const headers = new Headers(options.headers || {});
  if (currentAccessToken) {
    headers.set("Authorization", `Bearer ${currentAccessToken}`);
  }

  let response = await fetch(url, { ...options, credentials: "include", headers });

  // If 401 Unauthorized occurs, attempt silent token refresh and retry original request
  if (response.status === 401) {
    try {
      const refreshed = await refreshTokenApi();
      if (onTokenRefreshed) {
        onTokenRefreshed(refreshed.access_token);
      }
      headers.set("Authorization", `Bearer ${refreshed.access_token}`);
      response = await fetch(url, { ...options, credentials: "include", headers });
    } catch (refreshErr) {
      // If refresh fails, session is expired
      return response;
    }
  }

  return response;
}


// ============================================================================
// Phase 4: Education System Interfaces & API Calls
// ============================================================================

export interface LessonSummary {
  id: string;
  module_id: string;
  title: string;
  slug: string;
  lesson_type: string;
  duration_minutes: number;
  is_preview: boolean;
  is_published: boolean;
  order_index: number;
  is_completed: boolean;
  is_accessible: boolean;
}

export interface LessonDetail extends LessonSummary {
  content_markdown?: string | null;
  video_url?: string | null;
  file_attachment_url?: string | null;
}

export interface ModuleItem {
  id: string;
  course_id: string;
  title: string;
  description?: string | null;
  order_index: number;
  lessons: LessonSummary[];
}

export interface CourseSummary {
  id: string;
  slug: string;
  title: string;
  description: string;
  cover_image_url?: string | null;
  category: string;
  difficulty: string;
  estimated_hours: number;
  access_type: string;
  price: number;
  free_preview_lessons_count: number;
  learning_objectives: string[];
  is_published: boolean;
  is_archived: boolean;
  created_by: string;
  created_at: string;
  updated_at: string;
  modules_count: number;
  lessons_count: number;
  total_duration_minutes: number;
  is_enrolled: boolean;
  progress_percentage: number;
}

export interface CourseDetail extends CourseSummary {
  modules: ModuleItem[];
}

export interface OfflineGroupItem {
  id: string;
  name: string;
  course_id: string;
  course_title?: string | null;
  instructor_id: string;
  instructor_name?: string | null;
  schedule_info?: string | null;
  is_active: boolean;
  students_count: number;
  created_at: string;
}

export async function fetchCourseCatalog(params?: {
  search?: string;
  category?: string;
  difficulty?: string;
  access_type?: string;
  is_published?: boolean | null;
  is_archived?: boolean | null;
  instructor_only?: boolean;
  skip?: number;
  limit?: number;
  accessToken?: string | null;
}): Promise<{ items: CourseSummary[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.search) query.set("search", params.search);
  if (params?.category) query.set("category", params.category);
  if (params?.difficulty) query.set("difficulty", params.difficulty);
  if (params?.access_type) query.set("access_type", params.access_type);
  if (params?.is_published !== undefined && params.is_published !== null) {
    query.set("is_published", String(params.is_published));
  }
  if (params?.is_archived !== undefined && params.is_archived !== null) {
    query.set("is_archived", String(params.is_archived));
  }
  if (params?.instructor_only) {
    query.set("instructor_only", "true");
  }
  if (params?.skip !== undefined) query.set("skip", String(params.skip));
  if (params?.limit !== undefined) query.set("limit", String(params.limit));

  const headers: HeadersInit = {};
  if (params?.accessToken) {
    headers["Authorization"] = `Bearer ${params.accessToken}`;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/courses?${query.toString()}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kurslarni yuklab bo'lmadi");
  }
  return data;
}

export async function fetchCourseDetail(
  slugOrId: string,
  accessToken?: string | null
): Promise<CourseDetail> {
  const headers: HeadersInit = {};
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${slugOrId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kurs tafsilotlarini yuklab bo'lmadi");
  }
  return data;
}

export async function createCourseApi(
  payload: {
    title: string;
    slug: string;
    description: string;
    category?: string;
    difficulty?: string;
    estimated_hours?: number;
    access_type?: string;
    price?: number;
    free_preview_lessons_count?: number;
    learning_objectives?: string[];
    cover_image_url?: string | null;
    is_published?: boolean;
  },
  accessToken: string
): Promise<CourseDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kurs yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function updateCourseApi(
  courseId: string,
  payload: Partial<CourseSummary>,
  accessToken: string
): Promise<CourseDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kursni yangilashda xatolik yuz berdi");
  }
  return data;
}

export async function deleteCourseApi(courseId: string, accessToken: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok && res.status !== 204) {
    const data = await res.json();
    throw new Error(data.error?.message || data.detail || "Kursni o'chirishda xatolik yuz berdi");
  }
}

export async function publishCourseApi(courseId: string, accessToken: string): Promise<CourseDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/publish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kursni chop etishda xatolik yuz berdi");
  }
  return data;
}

export async function unpublishCourseApi(courseId: string, accessToken: string): Promise<CourseDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/unpublish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kursni qoralamaga qaytarishda xatolik yuz berdi");
  }
  return data;
}

export async function archiveCourseApi(courseId: string, accessToken: string): Promise<CourseDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/archive`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kursni arxivlashda xatolik yuz berdi");
  }
  return data;
}

export async function enrollCourseApi(
  courseId: string,
  accessToken: string
): Promise<{ success: boolean; message: string; enrolled: boolean }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/enroll`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Kursga yozilishda xatolik yuz berdi");
  }
  return data;
}

export async function fetchLessonDetail(
  courseId: string,
  lessonId: string,
  accessToken?: string | null
): Promise<LessonDetail> {
  const headers: HeadersInit = {};
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/lessons/${lessonId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Dars materialini ochib bo'lmadi");
  }
  return data;
}

export async function completeLessonApi(
  courseId: string,
  lessonId: string,
  accessToken: string
): Promise<{
  success: boolean;
  lesson_id: string;
  course_id: string;
  is_completed: boolean;
  completed_lessons_count: number;
  total_lessons_count: number;
  course_progress_percentage: number;
}> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/lessons/${lessonId}/complete`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Darsni yakunlashda xatolik yuz berdi");
  }
  return data;
}

export async function createModuleApi(
  courseId: string,
  payload: { title: string; description?: string; order_index?: number },
  accessToken: string
): Promise<{ id: string; title: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/${courseId}/modules`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Modul yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function createLessonApi(
  moduleId: string,
  payload: {
    title: string;
    slug: string;
    lesson_type?: string;
    content_markdown?: string;
    video_url?: string;
    file_attachment_url?: string;
    duration_minutes?: number;
    is_preview?: boolean;
    order_index?: number;
  },
  accessToken: string
): Promise<{ id: string; title: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/modules/${moduleId}/lessons`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Dars yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function uploadCourseAssetApi(
  file: File,
  folder = "courses",
  accessToken: string
): Promise<{ url: string; filename: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${API_BASE_URL}/api/v1/courses/upload?folder=${folder}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
    body: formData,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Faylni yuklashda xatolik yuz berdi");
  }
  return data;
}

export async function fetchOfflineGroups(accessToken: string): Promise<OfflineGroupItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/courses/offline-groups/list`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Offline guruhlarni yuklab bo'lmadi");
  }
  return data;
}

// ============================================================================
// Phase 5: Roadmap Engine Interfaces & API
// ============================================================================

export interface RoadmapResource {
  id: string;
  topic_id: string;
  resource_type: string; // text, doc_link, video, pdf, code, practical, course_ref, lesson_ref, lab_ref
  title: string;
  url?: string | null;
  content?: string | null;
  course_id?: string | null;
  lesson_id?: string | null;
  lab_id?: string | null;
  order_index: number;
}

export interface PrerequisiteInfo {
  topic_id: string;
  prerequisite_topic_id: string;
  title: string;
  is_completed: boolean;
}

export interface RoadmapTopicSummary {
  id: string;
  stage_id: string;
  title: string;
  slug: string;
  description: string;
  order_index: number;
  estimated_minutes: number;
  is_published: boolean;
  is_completed: boolean;
  is_unlocked: boolean;
  prerequisites_count: number;
  resources_count: number;
}

export interface RoadmapTopicDetail extends RoadmapTopicSummary {
  learning_objectives: string[];
  resources: RoadmapResource[];
  prerequisites: PrerequisiteInfo[];
}

export interface RoadmapStageDetail {
  id: string;
  roadmap_id: string;
  title: string;
  description?: string | null;
  order_index: number;
  topics: RoadmapTopicSummary[];
  total_topics: number;
  completed_topics: number;
  progress_percentage: number;
}

export interface RoadmapSummary {
  id: string;
  slug: string;
  title: string;
  description: string;
  icon?: string | null;
  category: string;
  difficulty: string;
  estimated_hours: number;
  required_knowledge?: string | null;
  learning_objectives: string[];
  skills_to_acquire: string[];
  created_by?: string | null;
  is_published: boolean;
  is_archived: boolean;
  version: number;
  created_at: string;
  updated_at: string;
  stages_count: number;
  topics_count: number;
  is_enrolled: boolean;
  progress_percentage: number;
}

export interface RoadmapDetail extends RoadmapSummary {
  stages: RoadmapStageDetail[];
  current_stage_id?: string | null;
  current_stage_title?: string | null;
}

export async function fetchRoadmaps(params?: {
  search?: string;
  category?: string;
  difficulty?: string;
  is_published?: boolean | null;
  is_archived?: boolean | null;
  instructor_only?: boolean;
  skip?: number;
  limit?: number;
  accessToken?: string | null;
}): Promise<{ items: RoadmapSummary[]; total: number }> {
  const query = new URLSearchParams();
  if (params?.search) query.set("search", params.search);
  if (params?.category) query.set("category", params.category);
  if (params?.difficulty) query.set("difficulty", params.difficulty);
  if (params?.is_published !== undefined && params.is_published !== null) {
    query.set("is_published", String(params.is_published));
  }
  if (params?.is_archived !== undefined && params.is_archived !== null) {
    query.set("is_archived", String(params.is_archived));
  }
  if (params?.instructor_only) {
    query.set("instructor_only", "true");
  }
  if (params?.skip !== undefined) query.set("skip", String(params.skip));
  if (params?.limit !== undefined) query.set("limit", String(params.limit));

  const headers: HeadersInit = {};
  if (params?.accessToken) {
    headers["Authorization"] = `Bearer ${params.accessToken}`;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps?${query.toString()}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmaplarni yuklab bo'lmadi");
  }
  return data;
}

export async function fetchRoadmapDetail(
  slugOrId: string,
  accessToken?: string | null
): Promise<RoadmapDetail> {
  const headers: HeadersInit = {};
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${slugOrId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmap tafsilotlarini yuklab bo'lmadi");
  }
  return data;
}

export async function enrollRoadmapApi(
  roadmapId: string,
  accessToken: string
): Promise<{ success: boolean; roadmap_id: string; enrolled: boolean; message: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/enroll`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmapga yozilishda xatolik yuz berdi");
  }
  return data;
}

export async function fetchUserRoadmaps(accessToken: string): Promise<RoadmapSummary[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/student/roadmaps`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Yozilgan roadmaplarni yuklab bo'lmadi");
  }
  return data;
}

export async function fetchTopicDetail(
  roadmapId: string,
  topicId: string,
  accessToken?: string | null
): Promise<RoadmapTopicDetail> {
  const headers: HeadersInit = {};
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }

  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/topics/${topicId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Mavzuni yuklab bo'lmadi");
  }
  return data;
}

export async function completeTopicApi(
  roadmapId: string,
  topicId: string,
  accessToken: string
): Promise<{
  success: boolean;
  topic_id: string;
  roadmap_id: string;
  stage_id: string;
  is_completed: boolean;
  stage_progress_percentage: number;
  roadmap_progress_percentage: number;
  is_roadmap_completed: boolean;
  completed_topics_count: number;
  total_topics_count: number;
  message: string;
}> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/topics/${topicId}/complete`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Mavzuni yakunlashda xatolik yuz berdi");
  }
  return data;
}

export async function createRoadmapApi(
  payload: {
    title: string;
    slug: string;
    description: string;
    icon?: string;
    category?: string;
    difficulty?: string;
    estimated_hours?: number;
    required_knowledge?: string;
    learning_objectives?: string[];
    skills_to_acquire?: string[];
    is_published?: boolean;
  },
  accessToken: string
): Promise<RoadmapDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmap yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function updateRoadmapApi(
  roadmapId: string,
  payload: Partial<RoadmapSummary>,
  accessToken: string
): Promise<RoadmapDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmapni yangilashda xatolik yuz berdi");
  }
  return data;
}

export async function deleteRoadmapApi(roadmapId: string, accessToken: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok && res.status !== 204) {
    const data = await res.json();
    throw new Error(data.error?.message || data.detail || "Roadmapni o'chirishda xatolik yuz berdi");
  }
}

export async function publishRoadmapApi(roadmapId: string, accessToken: string): Promise<RoadmapDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/publish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmapni chop etishda xatolik yuz berdi");
  }
  return data;
}

export async function unpublishRoadmapApi(roadmapId: string, accessToken: string): Promise<RoadmapDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/unpublish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmapni qoralamaga olishda xatolik yuz berdi");
  }
  return data;
}

export async function archiveRoadmapApi(roadmapId: string, accessToken: string): Promise<RoadmapDetail> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/archive`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Roadmapni arxivlashda xatolik yuz berdi");
  }
  return data;
}

export async function createStageApi(
  roadmapId: string,
  payload: { title: string; description?: string; order_index?: number },
  accessToken: string
): Promise<{ id: string; title: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/${roadmapId}/stages`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Bosqich yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function createTopicApi(
  stageId: string,
  payload: {
    title: string;
    slug: string;
    description: string;
    learning_objectives?: string[];
    estimated_minutes?: number;
    order_index?: number;
    is_published?: boolean;
  },
  accessToken: string
): Promise<{ id: string; title: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/stages/${stageId}/topics`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Mavzu yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function addTopicResourceApi(
  topicId: string,
  payload: {
    resource_type: string;
    title: string;
    url?: string;
    content?: string;
    course_id?: string;
    lesson_id?: string;
  },
  accessToken: string
): Promise<RoadmapResource> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/topics/${topicId}/resources`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Resurs qo'shishda xatolik yuz berdi");
  }
  return data;
}

export async function addTopicPrerequisiteApi(
  topicId: string,
  prerequisiteTopicId: string,
  accessToken: string
): Promise<{ success: boolean; message: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/roadmaps/topics/${topicId}/prerequisites`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ prerequisite_topic_id: prerequisiteTopicId }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Prerequisite bog'lashda xatolik yuz berdi");
  }
  return data;
}


// ============================================================================
// Phase 6: Lab Builder Interfaces & APIs
// ============================================================================

export interface LabSummaryItem {
  id: string;
  title: string;
  slug: string;
  description: string;
  lab_type: "file_based" | "docker" | "vm" | "web" | "network" | "ctf";
  difficulty: "beginner" | "easy" | "medium" | "hard" | "insane";
  category: string;
  estimated_time_minutes: number;
  points: number;
  is_published: boolean;
  status: "draft" | "validated" | "published" | "unpublished" | "archived";
  is_archived: boolean;
  version: number;
  created_by?: string;
  created_at: string;
  updated_at: string;
}

export interface LabDetailItem extends LabSummaryItem {
  config: any;
  can_edit: boolean;
}

export interface LabValidateResult {
  is_valid: boolean;
  errors: string[];
  canonical_config?: any;
}

export interface LabTemplateItem {
  id: string;
  title: string;
  slug: string;
  description: string;
  lab_type: string;
  difficulty: string;
  category: string;
  is_system: boolean;
  created_by?: string;
  created_at: string;
  updated_at: string;
  config?: any;
}

export interface LabVersionItem {
  id: string;
  lab_id: string;
  version: number;
  title: string;
  changelog?: string;
  created_by?: string;
  created_at: string;
  config?: any;
}

export interface LabAuditLogItem {
  id: string;
  lab_id: string;
  user_id?: string;
  action: string;
  details?: any;
  ip_address?: string;
  created_at: string;
}

export async function fetchLabs(filters: {
  lab_type?: string;
  difficulty?: string;
  category?: string;
  search?: string;
} = {}): Promise<LabSummaryItem[]> {
  const params = new URLSearchParams();
  if (filters.lab_type) params.append("lab_type", filters.lab_type);
  if (filters.difficulty) params.append("difficulty", filters.difficulty);
  if (filters.category) params.append("category", filters.category);
  if (filters.search) params.append("search", filters.search);

  const res = await fetch(`${API_BASE_URL}/api/v1/labs?${params.toString()}`);
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriyalarni yuklashda xatolik");
  }
  return data;
}

export async function fetchLabDetail(slugOrId: string, accessToken?: string | null): Promise<LabDetailItem> {
  const headers: HeadersInit = {};
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/detail/${slugOrId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriya topilmadi");
  }
  return data;
}

export async function fetchManagedLabs(
  filters: {
    lab_type?: string;
    difficulty?: string;
    category?: string;
    status?: string;
    search?: string;
    instructor_only?: boolean;
  } = {},
  accessToken: string
): Promise<LabSummaryItem[]> {
  const params = new URLSearchParams();
  if (filters.lab_type) params.append("lab_type", filters.lab_type);
  if (filters.difficulty) params.append("difficulty", filters.difficulty);
  if (filters.category) params.append("category", filters.category);
  if (filters.status) params.append("status", filters.status);
  if (filters.search) params.append("search", filters.search);
  if (filters.instructor_only) params.append("instructor_only", "true");

  const res = await fetch(`${API_BASE_URL}/api/v1/labs/manage/all?${params.toString()}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriyalarni yuklashda xatolik");
  }
  return data;
}

export async function createLabApi(config: any, accessToken: string): Promise<LabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ config }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriya yaratishda xatolik yuz berdi");
  }
  return data;
}

export async function updateLabApi(
  labId: string,
  config: any,
  changelog: string | undefined,
  accessToken: string
): Promise<LabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ config, changelog }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriyani yangilashda xatolik yuz berdi");
  }
  return data;
}

export async function publishLabApi(labId: string, accessToken: string): Promise<LabSummaryItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/publish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriyani e'lon qilishda xatolik");
  }
  return data;
}

export async function unpublishLabApi(labId: string, accessToken: string): Promise<LabSummaryItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/unpublish`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriyani nashrdan olishda xatolik");
  }
  return data;
}

export async function archiveLabApi(labId: string, accessToken: string): Promise<LabSummaryItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/archive`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriyani arxivlashda xatolik");
  }
  return data;
}

export async function deleteLabApi(labId: string, accessToken: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.error?.message || data.detail || "Laboratoriyani o'chirishda xatolik");
  }
}

export async function validateLabConfigApi(
  payload: { raw_content?: string; format?: "yaml" | "json"; config?: any },
  accessToken: string
): Promise<LabValidateResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/validate`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Validatsiya so'rovida xatolik");
  }
  return data;
}

export async function importLabConfigApi(
  content: string,
  format: "yaml" | "json",
  accessToken: string
): Promise<LabValidateResult> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/import`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ content, format }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Import qilishda xatolik");
  }
  return data;
}

export async function exportLabConfigApi(
  labId: string,
  format: "yaml" | "json",
  accessToken: string
): Promise<{ format: string; content: string }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/export?format=${format}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Eksport qilishda xatolik");
  }
  return data;
}

export async function fetchLabVersionsApi(labId: string, accessToken: string): Promise<LabVersionItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/versions`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Versiyalarni yuklashda xatolik");
  }
  return data;
}

export async function fetchLabAuditLogsApi(labId: string, accessToken: string): Promise<LabAuditLogItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/audit-logs`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Audit jurnallarini yuklashda xatolik");
  }
  return data;
}

export async function fetchLabTemplatesApi(
  filters: { lab_type?: string; category?: string; search?: string } = {},
  accessToken: string
): Promise<LabTemplateItem[]> {
  const params = new URLSearchParams();
  if (filters.lab_type) params.append("lab_type", filters.lab_type);
  if (filters.category) params.append("category", filters.category);
  if (filters.search) params.append("search", filters.search);

  const res = await fetch(`${API_BASE_URL}/api/v1/labs/templates/all?${params.toString()}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Shablonlarni yuklashda xatolik");
  }
  return data;
}

export async function fetchLabTemplateDetailApi(
  templateId: string,
  accessToken: string
): Promise<LabTemplateItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/templates/${templateId}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Shablonni yuklashda xatolik");
  }
  return data;
}

export async function createLabTemplateApi(
  payload: {
    title: string;
    slug: string;
    description: string;
    lab_type: string;
    difficulty: string;
    category: string;
    config: any;
    is_system?: boolean;
  },
  accessToken: string
): Promise<LabTemplateItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/templates`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Shablon yaratishda xatolik");
  }
  return data;
}

export async function instantiateLabFromTemplateApi(
  templateId: string,
  title: string,
  slug: string,
  accessToken: string
): Promise<LabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/labs/templates/${templateId}/instantiate`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ title, slug }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Shablondan laboratoriya yaratishda xatolik");
  }
  return data;
}

// -------------------------------------------------------------
// Phase 7: Docker Lab Engine API
// -------------------------------------------------------------
export interface LabSessionItem {
  id: string;
  lab_id: string;
  user_id: string;
  lab_title: string;
  lab_slug: string;
  lab_version: number;
  status: string;
  worker_id?: string | null;
  ip_address?: string | null;
  port?: number | null;
  connection_details: Record<string, any>;
  access_token?: string | null;
  access_url?: string | null;
  expires_at: string;
  time_remaining_seconds: number;
  cpu_usage_percent?: number | null;
  memory_usage_mb?: number | null;
  storage_usage_mb?: number | null;
  execution_mode?: "REAL_DOCKER" | "SIMULATION" | "DOCKER_UNAVAILABLE" | string;
  is_simulated?: boolean;
  started_at?: string | null;
  stopped_at?: string | null;
  failure_reason?: string | null;
  created_at: string;
}

export interface LabSessionEventItem {
  id: string;
  session_id: string;
  from_status?: string | null;
  to_status: string;
  event_type: string;
  message?: string | null;
  metadata_json: Record<string, any>;
  created_at: string;
}

export interface LabWorkerItem {
  id: string;
  worker_id: string;
  hostname: string;
  ip_address: string;
  status: string;
  docker_version?: string | null;
  daemon_connected: boolean;
  max_concurrent_sessions: number;
  current_sessions_count: number;
  total_cpu_cores?: number | null;
  total_memory_mb?: number | null;
  available_memory_mb?: number | null;
  last_heartbeat_at: string;
  is_healthy: boolean;
}

export interface LabEngineHealthItem {
  status: string;
  daemon_connected: boolean;
  docker_version?: string | null;
  active_workers_count: number;
  active_sessions_count: number;
  total_capacity: number;
  used_capacity: number;
  execution_mode?: string;
  simulation_mode: boolean;
  is_simulated?: boolean;
  message: string;
}

export async function startLabSessionApi(
  labId: string,
  customTimeoutMinutes?: number,
  accessToken?: string | null
): Promise<LabSessionItem> {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/sessions`, {
    method: "POST",
    headers,
    body: JSON.stringify({ custom_timeout_minutes: customTimeoutMinutes }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Laboratoriya sessiyasini ishga tushirib bo'lmadi");
  }
  return data;
}

export async function fetchActiveLabSessionApi(
  labId: string,
  accessToken?: string | null
): Promise<LabSessionItem | null> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/sessions/active`, { headers });
  if (res.status === 404 || res.status === 204) return null;
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Faol sessiyani yuklab bo'lmadi");
  }
  return data;
}

export async function fetchStudentLabSessionsApi(accessToken?: string | null): Promise<LabSessionItem[]> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Talaba laboratoriya sessiyalarini yuklab bo'lmadi");
  }
  return data;
}

export async function fetchLabSessionDetailApi(
  sessionId: string,
  accessToken?: string | null
): Promise<LabSessionItem> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Sessiya ma'lumotlarini yuklab bo'lmadi");
  }
  return data;
}

export async function stopLabSessionApi(
  sessionId: string,
  accessToken?: string | null
): Promise<LabSessionItem> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}/stop`, {
    method: "POST",
    headers,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Sessiyani to'xtatib bo'lmadi");
  }
  return data;
}

export async function restartLabSessionApi(
  sessionId: string,
  accessToken?: string | null
): Promise<LabSessionItem> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}/restart`, {
    method: "POST",
    headers,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Sessiyani qayta ishga tushirib bo'lmadi");
  }
  return data;
}

export async function terminateLabSessionApi(
  sessionId: string,
  accessToken?: string | null
): Promise<LabSessionItem> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}/terminate`, {
    method: "POST",
    headers,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Sessiyani yakunlab bo'lmadi");
  }
  return data;
}

export async function extendLabSessionApi(
  sessionId: string,
  minutes: number = 30,
  accessToken?: string | null
): Promise<LabSessionItem> {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}/extend`, {
    method: "POST",
    headers,
    body: JSON.stringify({ minutes }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Sessiyani uzaytirib bo'lmadi");
  }
  return data;
}

export async function verifyLabSessionFlagApi(
  sessionId: string,
  taskId: string,
  flag: string,
  accessToken?: string | null
): Promise<{ correct: boolean; points_awarded: number; message: string; task_id: string }> {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}/verify-flag`, {
    method: "POST",
    headers,
    body: JSON.stringify({ task_id: taskId, flag }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Bayroqni tekshirib bo'lmadi");
  }
  return data;
}

export async function fetchLabSessionEventsApi(
  sessionId: string,
  accessToken?: string | null
): Promise<LabSessionEventItem[]> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/lab-sessions/${sessionId}/events`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Hodisalar jurnalini yuklab bo'lmadi");
  }
  return data;
}

export async function fetchAdminLabWorkersApi(accessToken: string): Promise<LabWorkerItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/lab-workers`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Ishchi tugunlarni yuklab bo'lmadi");
  }
  return data;
}

export async function fetchAdminLabSessionsApi(
  accessToken: string,
  statusFilter?: string
): Promise<LabSessionItem[]> {
  const query = statusFilter ? `?status=${statusFilter}` : "";
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/lab-sessions${query}`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Barcha laboratoriya sessiyalarini yuklab bo'lmadi");
  }
  return data;
}

export async function fetchAdminLabEngineHealthApi(accessToken: string): Promise<LabEngineHealthItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/lab-engine/health`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Dvigatel holatini yuklab bo'lmadi");
  }
  return data;
}

export async function adminSweepExpiredSessionsApi(
  accessToken: string
): Promise<{ message: string; swept_count: number }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/lab-sessions/sweep-expired`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "Tozalashni bajarib bo'lmadi");
  }
  return data;
}

// ============================================================================
// Phase 8: VM / SSH Infrastructure Interfaces & API Helpers
// ============================================================================

export interface VMItem {
  id: string;
  user_id: string;
  lab_id?: string | null;
  lab_session_id?: string | null;
  vm_name: string;
  provider_type: string;
  provider_vm_id?: string | null;
  node: string;
  resource_profile: string;
  cpu_cores: number;
  memory_mb: number;
  disk_gb: number;
  status: string;
  ip_address?: string | null;
  ssh_port: number;
  ssh_user: string;
  is_ssh_ready: boolean;
  started_at?: string | null;
  stopped_at?: string | null;
  expires_at: string;
  time_remaining_seconds: number;
  terminated_at?: string | null;
  failure_reason?: string | null;
  is_simulated: boolean;
  execution_mode: string;
  created_at: string;
}

export async function startLabVMApi(
  labId: string,
  profileName: string = "small",
  accessToken?: string | null
): Promise<VMItem> {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/labs/${labId}/vm-sessions`, {
    method: "POST",
    headers,
    body: JSON.stringify({ profile_name: profileName }),
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "VM ishga tushirishda xatolik yuz berdi");
  }
  return data;
}

export async function fetchVMDetailApi(
  vmId: string,
  accessToken?: string | null
): Promise<VMItem> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/vms/${vmId}`, { headers });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || "VM ma'lumotini olishda xatolik");
  }
  return data;
}

export async function performVMActionApi(
  vmId: string,
  action: "start" | "stop" | "restart" | "terminate",
  accessToken?: string | null
): Promise<{ success: boolean; vm_id: string; status: string; message: string }> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/vms/${vmId}/${action}`, {
    method: "POST",
    headers,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error?.message || data.detail || `VM ${action} bajarilmadi`);
  }
  return data;
}

// ============================================================================
// Phase 9: Advanced Labs Interfaces & API Helpers
// ============================================================================

export interface AdvancedLabHintItem {
  id: string;
  order_index: number;
  point_penalty: number;
  requires_previous_hint: boolean;
  is_unlocked: boolean;
  is_available: boolean;
  content?: string | null;
}

export interface AdvancedLabTaskItem {
  id: string;
  order_index: number;
  title: string;
  description: string;
  points: number;
  flag_format_hint: string;
  is_required: boolean;
  is_completed: boolean;
  attempts_used: number;
  max_attempts: number;
  hints: AdvancedLabHintItem[];
}

export interface AdvancedLabStageItem {
  id: string;
  order_index: number;
  title: string;
  description: string;
  stage_completion_bonus: number;
  requires_previous_stage: boolean;
  is_unlocked: boolean;
  is_completed: boolean;
  tasks: AdvancedLabTaskItem[];
}

export interface AdvancedLabSummaryItem {
  id: string;
  slug: string;
  title: string;
  description: string;
  category: string;
  difficulty: string;
  estimated_minutes: number;
  environment_type: string;
  max_score: number;
  is_active: boolean;
  user_status?: string | null;
  user_score: number;
}

export interface AdvancedLabDetailItem extends AdvancedLabSummaryItem {
  scenario: string;
  learning_objectives: string[];
  prerequisites: string[];
  linked_lab_id?: string | null;
  completion_bonus: number;
  max_flag_attempts_per_task: number;
  incorrect_attempt_penalty: number;
  progress_id?: string | null;
  user_status: string;
  current_stage_order: number;
  lab_session_id?: string | null;
  vm_id?: string | null;
  stages: AdvancedLabStageItem[];
}

export async function fetchAdvancedLabs(params?: {
  category?: string;
  difficulty?: string;
  search?: string;
  accessToken?: string | null;
}): Promise<AdvancedLabSummaryItem[]> {
  const qs = new URLSearchParams();
  if (params?.category) qs.set("category", params.category);
  if (params?.difficulty) qs.set("difficulty", params.difficulty);
  if (params?.search) qs.set("search", params.search);
  const headers: HeadersInit = {};
  if (params?.accessToken) headers["Authorization"] = `Bearer ${params.accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/advanced-labs?${qs.toString()}`, { headers });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Kengaytirilgan laboratoriyalarni yuklab bo'lmadi");
  return data;
}

export async function fetchAdvancedLabDetail(
  slugOrId: string,
  accessToken?: string | null
): Promise<AdvancedLabDetailItem> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/advanced-labs/${slugOrId}`, { headers });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Laboratoriya tafsilotlarini yuklab bo'lmadi");
  return data;
}

export async function startAdvancedLabApi(
  labId: string,
  accessToken?: string | null
): Promise<{
  progress_id: string;
  lab_id: string;
  environment_type: string;
  execution_status: string;
  is_simulated: boolean;
  lab_session_id?: string | null;
  vm_id?: string | null;
  message: string;
}> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/advanced-labs/${labId}/start`, {
    method: "POST",
    headers,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Muhitni ishga tushirib bo'lmadi");
  return data;
}

export async function submitAdvancedLabFlagApi(
  labId: string,
  taskId: string,
  flag: string,
  accessToken?: string | null
): Promise<{
  correct: boolean;
  already_solved: boolean;
  points_delta: number;
  bonus_awarded: number;
  new_score: number;
  stage_completed: boolean;
  lab_completed: boolean;
  message: string;
}> {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/advanced-labs/${labId}/tasks/${taskId}/submit`, {
    method: "POST",
    headers,
    body: JSON.stringify({ flag }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Bayroqni tekshirishda xatolik");
  return data;
}

export async function unlockAdvancedLabHintApi(
  labId: string,
  hintId: string,
  accessToken?: string | null
): Promise<{
  hint_id: string;
  content: string;
  penalty_applied: number;
  already_unlocked: boolean;
  new_score: number;
}> {
  const headers: HeadersInit = {};
  if (accessToken) headers["Authorization"] = `Bearer ${accessToken}`;

  const res = await fetch(`${API_BASE_URL}/api/v1/advanced-labs/${labId}/hints/${hintId}/unlock`, {
    method: "POST",
    headers,
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Maslahatni ochib bo'lmadi");
  return data;
}

export async function adminListAdvancedLabsApi(
  accessToken: string
): Promise<AdvancedLabSummaryItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Admin laboratoriyalarini yuklab bo'lmadi");
  return data;
}

export async function adminCreateAdvancedLabApi(
  payload: any,
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Laboratoriya yaratib bo'lmadi");
  return data;
}

export async function adminToggleAdvancedLabStatusApi(
  labId: string,
  isActive: boolean,
  accessToken: string
): Promise<{ id: string; is_active: boolean }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}/status`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ is_active: isActive }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Holatni o'zgartirib bo'lmadi");
  return data;
}

export async function adminPreviewAdvancedLabApi(
  labId: string,
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}/preview`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Laboratoriyani ko'rib chiqib bo'lmadi");
  return data;
}

export async function adminUpdateAdvancedLabApi(
  labId: string,
  payload: any,
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Laboratoriyani yangilab bo'lmadi");
  return data;
}

export async function adminReorderStagesApi(
  labId: string,
  stageIds: string[],
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}/stages/reorder`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ stage_ids: stageIds }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Bosqichlarni tartiblab bo'lmadi");
  return data;
}

export async function adminAddStageApi(
  labId: string,
  payload: any,
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}/stages`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Bosqich qo'shib bo'lmadi");
  return data;
}

export async function adminUpdateTaskApi(
  labId: string,
  taskId: string,
  payload: any,
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}/tasks/${taskId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Topshiriqni yangilab bo'lmadi");
  return data;
}

export async function adminUpdateHintApi(
  labId: string,
  hintId: string,
  payload: any,
  accessToken: string
): Promise<AdvancedLabDetailItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/advanced-labs/${labId}/hints/${hintId}`, {
    method: "PUT",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Maslahatni yangilab bo'lmadi");
  return data;
}


// ===========================================================================
// Phase 10 — Monetization API Types & Helpers
// ===========================================================================

export interface PlanFeatureItem {
  feature_key: string;
  feature_value: string;
}

export interface SubscriptionPlanItem {
  id: string;
  slug: string;
  name: string;
  description: string;
  price_monthly: string;
  price_annual: string;
  currency: string;
  trial_days: number;
  is_trial_eligible: boolean;
  max_active_labs: number;
  max_lab_runtime_minutes: number;
  vm_resource_profile: string;
  is_active: boolean;
  display_order: number;
  features: PlanFeatureItem[];
}

export interface SubscriptionItem {
  id: string;
  user_id: string;
  plan_id: string;
  plan_slug: string;
  plan_name: string;
  status: string;
  billing_interval: string;
  current_period_start?: string | null;
  current_period_end?: string | null;
  trial_start?: string | null;
  trial_end?: string | null;
  cancel_at_period_end: boolean;
  cancelled_at?: string | null;
  created_at: string;
}

export interface CheckoutResponseItem {
  payment_id: string;
  provider: string;
  provider_transaction_id?: string | null;
  amount: string;
  currency: string;
  status: string;
  checkout_url?: string | null;
  is_sandbox: boolean;
  is_configured: boolean;
  message: string;
}

export interface PaymentItem {
  id: string;
  user_id: string;
  subscription_id?: string | null;
  plan_id: string;
  provider: string;
  provider_transaction_id?: string | null;
  amount: string;
  currency: string;
  billing_interval: string;
  status: string;
  paid_at?: string | null;
  created_at: string;
}

export interface ReferralDashboardItem {
  referral_code: string;
  total_referrals: number;
  qualified_referrals: number;
  total_reward_days: number;
  referrals: Array<{
    id: string;
    status: string;
    created_at: string;
    qualified_at?: string | null;
  }>;
}

export interface FinancialAnalyticsItem {
  gross_collected_amount: string;
  total_refunded_amount: string;
  net_revenue_amount: string;
  currency: string;
  successful_payments_count: number;
  failed_payments_count: number;
  active_subscriptions_count: number;
  trialing_subscriptions_count: number;
  cancelled_subscriptions_count: number;
  revenue_by_plan: Array<{ plan_name: string; revenue: string }>;
}

export async function listSubscriptionPlansApi(): Promise<SubscriptionPlanItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/plans`);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Tariflarni yuklab bo'lmadi");
  return data;
}

export async function getMySubscriptionApi(accessToken: string): Promise<SubscriptionItem | null> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/subscription`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Obunani yuklab bo'lmadi");
  return data;
}

export async function startFreeTrialApi(planSlug: string, accessToken: string): Promise<SubscriptionItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/trial/start`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ plan_slug: planSlug }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Bepul sinovni boshlab bo'lmadi");
  return data;
}

export async function initiateCheckoutApi(
  payload: {
    plan_slug: string;
    billing_interval: "monthly" | "annual";
    provider: "payme" | "click";
    idempotency_key: string;
  },
  accessToken: string
): Promise<CheckoutResponseItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/checkout`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "To'lovni boshlab bo'lmadi");
  return data;
}

export async function cancelMySubscriptionApi(
  immediate: boolean,
  accessToken: string
): Promise<SubscriptionItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/subscription/cancel`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ immediate }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Obunani bekor qilib bo'lmadi");
  return data;
}

export async function listMyPaymentsApi(accessToken: string): Promise<PaymentItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/payments`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "To'lovlar tarixini yuklab bo'lmadi");
  return data;
}

export async function getReferralDashboardApi(accessToken: string): Promise<ReferralDashboardItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/referrals/dashboard`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Referal ma'lumotlarini yuklab bo'lmadi");
  return data;
}

export async function applyReferralCodeApi(code: string, accessToken: string): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/api/v1/monetization/referrals/apply`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ referral_code: code }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Referal kodini qo'llab bo'lmadi");
  return data;
}

export async function adminGetFinancialAnalyticsApi(accessToken: string): Promise<FinancialAnalyticsItem> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/monetization/analytics`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Moliyaviy tahlilni yuklab bo'lmadi");
  return data;
}

export async function adminListMonetizationPlansApi(accessToken: string): Promise<SubscriptionPlanItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/monetization/plans`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Tariflarni yuklab bo'lmadi");
  return data;
}

export async function adminListMonetizationSubscriptionsApi(accessToken: string): Promise<SubscriptionItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/monetization/subscriptions`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Obunalarni yuklab bo'lmadi");
  return data;
}

export async function adminListMonetizationPaymentsApi(accessToken: string): Promise<PaymentItem[]> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/monetization/payments`, {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "To'lovlarni yuklab bo'lmadi");
  return data;
}

export async function adminRefundPaymentApi(
  paymentId: string,
  reason: string,
  accessToken: string
): Promise<any> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/monetization/payments/${paymentId}/refund`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({ reason }),
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Refund amalga oshmadi");
  return data;
}

export async function adminRunExpireSweepApi(accessToken: string): Promise<{ expired_count: number }> {
  const res = await fetch(`${API_BASE_URL}/api/v1/admin/monetization/subscriptions/expire-sweep`, {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || "Muddati tugaganlarni yopishda xato");
  return data;
}
