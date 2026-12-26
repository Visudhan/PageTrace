import { useReducer } from "react";

import { DEFAULT_TOP_K } from "@/lib/constants";
import type { BannerMessage, SearchMode } from "@/types/ui";
import { MIN_COMPARE_CANDIDATES } from "@/lib/constants";

export interface WorkspaceState {
  mode: SearchMode;
  compareK: number;
  question: string;
  submittedQuestion: string;
  k: number;
  rerank: boolean;
  selectedDocumentIds: string[];
  selectedChunkId: string | null;
  banners: BannerMessage[];
  sourceOpen: boolean;
  uploadOpen: boolean;
  mobileNavOpen: boolean;
  sidebarCollapsed: boolean;
}

export type WorkspaceAction =
  | { type: "SET_MODE"; mode: SearchMode }
  | { type: "SET_COMPARE_K"; k: number }
  | { type: "SET_QUESTION"; question: string }
  | { type: "SET_K"; k: number }
  | { type: "SET_RERANK"; rerank: boolean }
  | { type: "TOGGLE_DOCUMENT"; documentId: string }
  | { type: "SET_DOCUMENT_FILTER"; documentIds: string[] }
  | { type: "CLEAR_DOCUMENT_FILTER" }
  | { type: "START_SEARCH"; question: string }
  | { type: "SELECT_SOURCE"; chunkId: string }
  | { type: "CLOSE_SOURCE" }
  | { type: "ADD_BANNER"; banner: BannerMessage }
  | { type: "DISMISS_BANNER"; id: string }
  | { type: "RESET_SEARCH" }
  | { type: "SET_UPLOAD_OPEN"; open: boolean }
  | { type: "SET_MOBILE_NAV_OPEN"; open: boolean }
  | { type: "TOGGLE_SIDEBAR" }
  | { type: "APPLY_SETTINGS"; defaultK: number; defaultRerank: boolean };

export function createInitialState(
  defaultK = DEFAULT_TOP_K,
  defaultRerank = false
): WorkspaceState {
  return {
    mode: "normal",
    compareK: MIN_COMPARE_CANDIDATES,
    question: "",
    submittedQuestion: "",
    k: defaultK,
    rerank: defaultRerank,
    selectedDocumentIds: [],
    selectedChunkId: null,
    banners: [],
    sourceOpen: false,
    uploadOpen: false,
    mobileNavOpen: false,
    sidebarCollapsed: false,
  };
}

export function workspaceReducer(
  state: WorkspaceState,
  action: WorkspaceAction
): WorkspaceState {
  switch (action.type) {
    case "SET_MODE":
      return { ...state, mode: action.mode, submittedQuestion: "", selectedChunkId: null, sourceOpen: false, banners: [] };
    case "SET_COMPARE_K":
      return { ...state, compareK: action.k };
    case "SET_QUESTION":
      return { ...state, question: action.question };
    case "SET_K":
      return { ...state, k: action.k };
    case "SET_RERANK":
      return { ...state, rerank: action.rerank };
    case "TOGGLE_DOCUMENT": {
      const exists = state.selectedDocumentIds.includes(action.documentId);
      return {
        ...state,
        selectedDocumentIds: exists
          ? state.selectedDocumentIds.filter((id) => id !== action.documentId)
          : [...state.selectedDocumentIds, action.documentId],
      };
    }
    case "SET_DOCUMENT_FILTER":
      return { ...state, selectedDocumentIds: action.documentIds };
    case "CLEAR_DOCUMENT_FILTER":
      return { ...state, selectedDocumentIds: [] };
    case "START_SEARCH":
      return {
        ...state,
        question: action.question,
        submittedQuestion: action.question,
        banners: [],
        selectedChunkId: null,
        sourceOpen: false,
      };
    case "SELECT_SOURCE":
      return { ...state, selectedChunkId: action.chunkId, sourceOpen: true };
    case "CLOSE_SOURCE":
      return { ...state, sourceOpen: false, selectedChunkId: null };
    case "ADD_BANNER":
      return {
        ...state,
        banners: [
          ...state.banners.filter((b) => b.text !== action.banner.text),
          action.banner,
        ].slice(-3),
      };
    case "DISMISS_BANNER":
      return { ...state, banners: state.banners.filter((b) => b.id !== action.id) };
    case "RESET_SEARCH":
      return {
        ...state,
        question: "",
        submittedQuestion: "",
        selectedChunkId: null,
        sourceOpen: false,
        banners: [],
      };
    case "SET_UPLOAD_OPEN":
      return { ...state, uploadOpen: action.open };
    case "SET_MOBILE_NAV_OPEN":
      return { ...state, mobileNavOpen: action.open };
    case "TOGGLE_SIDEBAR":
      return { ...state, sidebarCollapsed: !state.sidebarCollapsed };
    case "APPLY_SETTINGS":
      return { ...state, k: action.defaultK, rerank: action.defaultRerank };
    default:
      return state;
  }
}

export function useWorkspaceState(defaultK: number, defaultRerank: boolean) {
  return useReducer(
    workspaceReducer,
    undefined,
    () => createInitialState(defaultK, defaultRerank)
  );
}
