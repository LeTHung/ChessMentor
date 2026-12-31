import { create } from "zustand";
import type { LearnerProfile, User } from "../../../contracts/types";
import type { BackendMode } from "./types";

const STORAGE_KEY = "chessmentor.tv1.session.v1";
const DEFAULT_DEVICE_TOKEN = "chessmentor-local-device";

interface PersistedState {
  activeUser: User | null;
  activeProfile: LearnerProfile | null;
  profileToken: string | null;
  deviceToken: string;
  backendMode: BackendMode;
}

function loadState(): PersistedState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<PersistedState>;
      return {
        activeUser: parsed.activeUser ?? null,
        activeProfile: parsed.activeProfile ?? null,
        profileToken: parsed.profileToken ?? null,
        deviceToken: parsed.deviceToken || DEFAULT_DEVICE_TOKEN,
        backendMode: parsed.backendMode === "mock" ? "mock" : "api",
      };
    }
  } catch {
    /* ignore corrupt storage */
  }
  return {
    activeUser: null,
    activeProfile: null,
    profileToken: null,
    deviceToken: DEFAULT_DEVICE_TOKEN,
    backendMode: "api",
  };
}

function persist(state: PersistedState): void {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    /* storage unavailable */
  }
}

interface LearnerStoreState extends PersistedState {
  setActiveAuth: (user: User, profile: LearnerProfile, profileToken: string) => void;
  setActiveProfile: (profile: LearnerProfile) => void;
  clearActive: () => void;
  setBackendMode: (mode: BackendMode) => void;
  setDeviceToken: (token: string) => void;
}

const initial = loadState();

export const useLearnerStore = create<LearnerStoreState>((set, get) => ({
  ...initial,
  setActiveAuth: (activeUser, activeProfile, profileToken) => {
    const next: PersistedState = {
      ...get(),
      activeUser,
      activeProfile,
      profileToken,
    };
    persist(next);
    set({ activeUser, activeProfile, profileToken });
  },
  setActiveProfile: (activeProfile) => {
    const next: PersistedState = { ...get(), activeProfile };
    persist(next);
    set({ activeProfile });
  },
  clearActive: () => {
    const next: PersistedState = {
      ...get(),
      activeUser: null,
      activeProfile: null,
      profileToken: null,
    };
    persist(next);
    set({ activeUser: null, activeProfile: null, profileToken: null });
  },
  setBackendMode: (backendMode) => {
    const next: PersistedState = {
      ...get(),
      backendMode,
      activeUser: null,
      activeProfile: null,
      profileToken: null,
    };
    persist(next);
    set({
      backendMode,
      activeUser: null,
      activeProfile: null,
      profileToken: null,
    });
  },
  setDeviceToken: (deviceToken) => {
    const next: PersistedState = { ...get(), deviceToken };
    persist(next);
    set({ deviceToken });
  },
}));

/** Handover interface for TV2 (training) and TV3 (recommendation) modules. */
export function getActiveLearnerHandover(): {
  user_id: string;
  profile_token: string;
  consent: boolean;
  rating: number;
  backend_mode: BackendMode;
} | null {
  const s = useLearnerStore.getState();
  if (!s.activeUser || !s.activeProfile || !s.profileToken) return null;
  return {
    user_id: s.activeUser.id,
    profile_token: s.profileToken,
    consent: s.activeUser.consent,
    rating: s.activeProfile.rating,
    backend_mode: s.backendMode,
  };
}
