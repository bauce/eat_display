const STORAGE_KEY = "color-scheme";

export function getStoredColorScheme() {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    return val === "light" || val === "dark" ? val : null;
  } catch {
    return null;
  }
}

export function getSystemPreference() {
  if (typeof window === "undefined" || !window.matchMedia) return "dark";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function getEffectiveScheme(stored = getStoredColorScheme()) {
  return stored ?? getSystemPreference();
}

export function applyColorScheme(scheme) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  const metaContent = scheme === "light" || scheme === "dark" ? scheme : "light dark";
  if (meta) {
    meta.setAttribute("content", metaContent);
  }
  try {
    if (scheme === "light" || scheme === "dark") {
      localStorage.setItem(STORAGE_KEY, scheme);
    } else {
      localStorage.removeItem(STORAGE_KEY);
    }
  } catch {
    // Ignore storage access errors in restricted contexts
  }
}

/**
 * Two-state comfort toggle per modern-web-guidance:
 * Switches to the opposite of currently rendered scheme; if that matches OS, removes override.
 */
export function toggleColorScheme() {
  const currentRendered = getEffectiveScheme();
  const target = currentRendered === "dark" ? "light" : "dark";
  const systemPref = getSystemPreference();
  const nextStored = target === systemPref ? null : target;
  applyColorScheme(nextStored);
  return nextStored;
}
