import { useCallback, useRef } from "react";

import { Sidebar, type SidebarContentProps } from "@/components/layout/Sidebar";
import { TopBar } from "@/components/layout/TopBar";
import { UploadDialog } from "@/components/documents/UploadDialog";
import { ResultsList } from "@/components/results/ResultsList";
import { ResultsSkeleton } from "@/components/results/ResultsSkeleton";
import { ComparisonWorkspace } from "@/components/comparison/ComparisonWorkspace";
import { SearchModeToggle } from "@/components/search/SearchModeToggle";
import { StatusBanners } from "@/components/results/StatusBanners";
import { SearchBar } from "@/components/search/SearchBar";
import { WelcomeState } from "@/components/search/WelcomeState";
import { MobileSourceDialog, SourcePanelContent } from "@/components/source/SourcePanel";
import { useDocuments } from "@/hooks/useDocuments";
import { useHealth } from "@/hooks/useHealth";
import { useHistory } from "@/hooks/useHistory";
import { useKeyboardShortcuts } from "@/hooks/useKeyboardShortcuts";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useSearch } from "@/hooks/useSearch";
import { useSettings } from "@/hooks/useSettings";
import { useWorkspaceState } from "@/hooks/useWorkspaceState";
import type { BannerMessage, HistoryEntry, SearchMode } from "@/types/ui";
import { MIN_COMPARE_CANDIDATES } from "@/lib/constants";

let bannerCounter = 0;
function makeBanner(banner: Omit<BannerMessage, "id">): BannerMessage {
  bannerCounter += 1;
  return { ...banner, id: `banner-${bannerCounter}` };
}

export function WorkspaceShell() {
  const { settings, updateSettings } = useSettings();
  const isDesktop = useMediaQuery("(min-width: 1280px)");

  const [state, dispatch] = useWorkspaceState(
    settings.defaultK,
    settings.defaultRerank
  );
  const { connection, checkHealth } = useHealth();
  const documentsState = useDocuments();
  const searchState = useSearch();
  const { history, addEntry, clearHistory } = useHistory(settings.persistHistory);

  const inputRef = useRef<HTMLTextAreaElement>(null);
  const sourceTriggerRef = useRef<HTMLElement | null>(null);
  const focusSearch = useCallback(() => {
    inputRef.current?.focus();
    inputRef.current?.select();
  }, []);
  useKeyboardShortcuts(focusSearch);

  const submitSearch = useCallback(
    async (overrides?: {
      question?: string;
      k?: number;
      rerank?: boolean;
      documentIds?: string[] | null;
      mode?: SearchMode;
    }) => {
      const question = (overrides?.question ?? state.question).trim();
      const mode = overrides?.mode ?? state.mode;
      const k = mode === "compare"
        ? Math.max(MIN_COMPARE_CANDIDATES, overrides?.k ?? state.compareK)
        : overrides?.k ?? state.k;
      const rerank = mode === "compare" ? true : overrides?.rerank ?? state.rerank;
      const documentIds =
        overrides?.documentIds !== undefined
          ? overrides.documentIds
          : state.selectedDocumentIds.length > 0
            ? state.selectedDocumentIds
            : null;

      if (!question) return;
      dispatch({ type: "START_SEARCH", question });
      const response = await searchState.runSearch({
        question,
        k,
        document_ids: documentIds,
        rerank,
      });
      if (response) {
        addEntry({
          question,
          k,
          rerank,
          documentIds,
          resultCount: response.results.length,
          ...(mode === "compare" ? { mode } : {}),
        });
      }
    },
    [
      state.question,
      state.k,
      state.rerank,
      state.mode,
      state.compareK,
      state.selectedDocumentIds,
      searchState,
      addEntry,
    ]
  );

  const handleUpload = useCallback(
    async (file: File) => {
      const result = await documentsState.upload(file);
      if (result.duplicate) {
        dispatch({
          type: "ADD_BANNER",
          banner: makeBanner({
            tone: "info",
            text: `Already in library: ${result.filename}. Existing record kept.`,
          }),
        });
      } else if (result.index_error) {
        dispatch({
          type: "ADD_BANNER",
          banner: makeBanner({
            tone: "warning",
            text: `Uploaded ${result.filename}, but indexing failed: ${result.index_error}`,
          }),
        });
      } else {
        dispatch({
          type: "ADD_BANNER",
          banner: makeBanner({
            tone: "success",
            text: `Indexed ${result.filename} (${result.page_count} pages, ${result.chunk_count} chunks).`,
          }),
        });
      }
      return result;
    },
    [documentsState]
  );

  const handleOpenHistory = useCallback(
    (entry: HistoryEntry) => {
      const mode = entry.mode ?? "normal";
      dispatch({ type: "SET_MODE", mode });
      dispatch({ type: "SET_DOCUMENT_FILTER", documentIds: entry.documentIds ?? [] });
      if (mode === "compare") dispatch({ type: "SET_COMPARE_K", k: Math.max(MIN_COMPARE_CANDIDATES, entry.k) });
      else {
        dispatch({ type: "SET_K", k: entry.k });
        dispatch({ type: "SET_RERANK", rerank: entry.rerank });
      }
      void submitSearch({
        question: entry.question,
        k: entry.k,
        rerank: entry.rerank,
        documentIds: entry.documentIds,
        mode,
      });
    },
    [submitSearch]
  );

  const handleNewSearch = useCallback(() => {
    searchState.clearResults();
    dispatch({ type: "RESET_SEARCH" });
    dispatch({ type: "APPLY_SETTINGS", defaultK: settings.defaultK, defaultRerank: settings.defaultRerank });
    dispatch({ type: "SET_MOBILE_NAV_OPEN", open: false });
    focusSearch();
  }, [searchState, focusSearch, settings.defaultK, settings.defaultRerank]);

  const selectedResult =
    searchState.response?.results.find((item) => item.chunk_id === state.selectedChunkId) ??
    null;

  const activeBanners: BannerMessage[] = [
    ...state.banners,
    ...(searchState.error
      ? [{ id: "search-error", tone: "error" as const, text: searchState.error }]
      : []),
  ];

  const sidebarProps: SidebarContentProps = {
    collapsed: state.sidebarCollapsed,
    documents: documentsState.documents,
    documentsLoading: documentsState.loading,
    documentsError: documentsState.error,
    indexIssues: documentsState.indexIssues,
    selectedDocumentIds: state.selectedDocumentIds,
    history,
    persistHistory: settings.persistHistory,
    onToggleCollapse: () => dispatch({ type: "TOGGLE_SIDEBAR" }),
    onNewSearch: handleNewSearch,
    onUpload: () => {
      dispatch({ type: "SET_MOBILE_NAV_OPEN", open: false });
      dispatch({ type: "SET_UPLOAD_OPEN", open: true });
    },
    onToggleDocument: (documentId) =>
      dispatch({ type: "TOGGLE_DOCUMENT", documentId }),
    onClearSelection: () => dispatch({ type: "CLEAR_DOCUMENT_FILTER" }),
    onRefreshDocuments: () => void documentsState.refresh(),
    onOpenHistory: (entry) => {
      dispatch({ type: "SET_MOBILE_NAV_OPEN", open: false });
      handleOpenHistory(entry);
    },
    onClearHistory: clearHistory,
  };

  const welcome = !state.submittedQuestion && !searchState.response && !searchState.loading;
  const comparing = state.mode === "compare";
  const selectSource = (chunkId: string) => {
    sourceTriggerRef.current = document.activeElement as HTMLElement | null;
    dispatch({ type: "SELECT_SOURCE", chunkId });
  };
  const searchBar = <div className="mx-auto w-full max-w-2xl space-y-3">
    <SearchModeToggle mode={state.mode} onChange={(mode) => {
      if (mode === state.mode) return;
      searchState.clearResults();
      dispatch({ type: "SET_MODE", mode });
    }} />
    <SearchBar
    question={state.question} k={comparing ? state.compareK : state.k} rerank={state.rerank}
    compare={comparing}
    loading={searchState.loading} hasDocuments={documentsState.documents.length > 0}
    filterCount={state.selectedDocumentIds.length}
    onQuestionChange={(question) => dispatch({ type: "SET_QUESTION", question })}
    onKChange={(k) => dispatch({ type: comparing ? "SET_COMPARE_K" : "SET_K", k })}
    onRerankChange={(rerank) => dispatch({ type: "SET_RERANK", rerank })}
    onClearFilter={() => dispatch({ type: "CLEAR_DOCUMENT_FILTER" })}
    onSubmit={() => void submitSearch()} focusRef={inputRef}
  /></div>;

  return (
    <div className="flex h-dvh overflow-hidden bg-background text-foreground">
      <Sidebar
        mobileOpen={state.mobileNavOpen}
        onMobileOpenChange={(open) => dispatch({ type: "SET_MOBILE_NAV_OPEN", open })}
        contentProps={sidebarProps}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          connection={connection}
          onRetryHealth={() => void checkHealth()}
          onOpenMobileNav={() => dispatch({ type: "SET_MOBILE_NAV_OPEN", open: true })}
          showInspection={settings.showInspection}
          onToggleInspection={() =>
            updateSettings({ showInspection: !settings.showInspection })
          }
        />

        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1 overflow-y-auto">
            <div className={"mx-auto w-full space-y-5 px-4 py-6 sm:px-8 sm:py-8 " +
              (comparing && !welcome ? "max-w-7xl " : "max-w-3xl ") +
              (welcome ? "flex min-h-full flex-col justify-center" : "")}>
              <StatusBanners
                banners={activeBanners}
                onDismiss={(id) => {
                  if (id === "search-error") searchState.clearError();
                  else dispatch({ type: "DISMISS_BANNER", id });
                }}
              />

              {welcome ? (
                <WelcomeState
                  hasDocuments={documentsState.documents.length > 0}
                  uploading={documentsState.uploading}
                  onUpload={handleUpload}
                  onSelectExample={(question) => {
                    dispatch({ type: "SET_QUESTION", question });
                    void submitSearch({ question });
                  }}
                >{searchBar}</WelcomeState>
              ) : (
                <>
                {searchBar}
                {comparing ? (
                  searchState.loading ? <ResultsSkeleton /> : searchState.response &&
                    <ComparisonWorkspace key={`${state.submittedQuestion}:${searchState.latencyMs}`}
                      question={state.submittedQuestion} response={searchState.response}
                      latencyMs={searchState.latencyMs} onSelectResult={selectSource} />
                ) : <ResultsList
                  question={state.submittedQuestion}
                  response={searchState.response}
                  loading={searchState.loading}
                  latencyMs={searchState.latencyMs}
                  selectedChunkId={state.selectedChunkId}
                  hasFilter={state.selectedDocumentIds.length > 0}
                  showInspection={settings.showInspection}
                  onSelectResult={selectSource}
                  onClearFilter={() => dispatch({ type: "CLEAR_DOCUMENT_FILTER" })}
                  onToggleInspection={() =>
                    updateSettings({ showInspection: !settings.showInspection })
                  }
                />}
                </>
              )}
            </div>
          </main>

          {isDesktop && !comparing && selectedResult && searchState.response && <aside
            aria-label="Source panel"
            className="w-[360px] shrink-0 overflow-y-auto border-l bg-card p-5 2xl:w-[400px]"
          >
              <SourcePanelContent
                key={selectedResult.chunk_id}
                result={selectedResult}
                response={searchState.response}
                latencyMs={searchState.latencyMs}
                showInspection={settings.showInspection}
                onClose={() => {
                  sourceTriggerRef.current?.focus();
                  dispatch({ type: "CLOSE_SOURCE" });
                }}
              />
          </aside>}
        </div>
      </div>

      <UploadDialog
        open={state.uploadOpen}
        onOpenChange={(open) => dispatch({ type: "SET_UPLOAD_OPEN", open })}
        uploading={documentsState.uploading}
        onUpload={handleUpload}
      />

      <MobileSourceDialog
        enabled={!isDesktop || comparing}
        result={selectedResult}
        response={searchState.response}
        latencyMs={searchState.latencyMs}
        showInspection={settings.showInspection}
        onClose={() => dispatch({ type: "CLOSE_SOURCE" })}
      />
    </div>
  );
}
