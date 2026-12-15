export const serverApiBase = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";
export const browserApiBase = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function serverGet<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${serverApiBase}/api/v1${path}`, { cache: "no-store" });
    if (!response.ok) return null;
    return (await response.json()) as T;
  } catch {
    return null;
  }
}

export async function browserGet<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${browserApiBase}/api/v1${path}`);
    if (!response.ok) return null;
    return (await response.json()) as T;
  } catch {
    return null;
  }
}
