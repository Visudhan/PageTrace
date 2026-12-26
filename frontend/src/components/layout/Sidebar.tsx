import { useState } from "react";
import { FileUp, PanelLeftClose, PanelLeftOpen, Plus } from "lucide-react";

import { BrandMark } from "@/components/layout/BrandMark";
import { SearchHistoryPanel } from "@/components/layout/SearchHistoryPanel";
import { SettingsMenu } from "@/components/layout/SettingsMenu";
import { DocumentLibrary } from "@/components/documents/DocumentLibrary";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import type { DocumentRecord } from "@/types/api";
import type { HistoryEntry } from "@/types/ui";

export interface SidebarContentProps {
  collapsed: boolean;
  mobile?: boolean;
  documents: DocumentRecord[];
  documentsLoading: boolean;
  documentsError: string | null;
  indexIssues: Record<string, string>;
  selectedDocumentIds: string[];
  history: HistoryEntry[];
  persistHistory: boolean;
  onToggleCollapse: () => void;
  onNewSearch: () => void;
  onUpload: () => void;
  onToggleDocument: (documentId: string) => void;
  onClearSelection: () => void;
  onRefreshDocuments: () => void;
  onOpenHistory: (entry: HistoryEntry) => void;
  onClearHistory: () => void;
}

function SidebarContent({
  collapsed,
  mobile = false,
  documents,
  documentsLoading,
  documentsError,
  indexIssues,
  selectedDocumentIds,
  history,
  persistHistory,
  onToggleCollapse,
  onNewSearch,
  onUpload,
  onToggleDocument,
  onClearSelection,
  onRefreshDocuments,
  onOpenHistory,
  onClearHistory,
}: SidebarContentProps) {
  const [settingsOpen, setSettingsOpen] = useState(false);

  return (
    <div className="flex h-full flex-col gap-4 p-3">
      <div className={"flex items-center justify-between gap-2 " + (collapsed && !mobile ? "flex-col" : "")}>
        <BrandMark collapsed={collapsed && !mobile} />
        {!mobile && (
          <Button
            type="button"
            variant="ghost"
            size="icon-xs"
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            onClick={onToggleCollapse}
          >
            {collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}
          </Button>
        )}
      </div>

      <div className={collapsed && !mobile ? "space-y-1.5" : "grid grid-cols-2 gap-1.5"}>
        <Button
          type="button"
          variant="default"
          size="sm"
          aria-label="New search"
          onClick={onNewSearch}
          className="w-full"
        >
          <Plus />
          {!(collapsed && !mobile) && "New search"}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-label="Upload document"
          onClick={onUpload}
          className="w-full"
        >
          <FileUp />
          {!(collapsed && !mobile) && "Upload"}
        </Button>
      </div>

      <Separator />

      {!(collapsed && !mobile) && (
        <div className="flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto">
          <DocumentLibrary
            documents={documents}
            loading={documentsLoading}
            error={documentsError}
            indexIssues={indexIssues}
            selectedDocumentIds={selectedDocumentIds}
            onToggleDocument={onToggleDocument}
            onClearSelection={onClearSelection}
            onRefresh={onRefreshDocuments}
            onUpload={onUpload}
          />
          <Separator />
          <SearchHistoryPanel
            history={history}
            persist={persistHistory}
            onOpen={onOpenHistory}
            onClear={onClearHistory}
          />
          <div className="mt-auto pt-2">
            <SettingsMenu open={settingsOpen} onOpenChange={setSettingsOpen} />
          </div>
        </div>
      )}
    </div>
  );
}

export function Sidebar({
  mobileOpen,
  onMobileOpenChange,
  contentProps,
}: {
  mobileOpen: boolean;
  onMobileOpenChange: (open: boolean) => void;
  contentProps: SidebarContentProps;
}) {
  return (
    <>
      <aside
        aria-label="Sidebar"
        className={
          "hidden shrink-0 border-r bg-background transition-[width] duration-150 lg:flex " +
          (contentProps.collapsed ? "w-16" : "w-64")
        }
      >
        <div className="w-full">
          <SidebarContent {...contentProps} />
        </div>
      </aside>

      <Dialog open={mobileOpen} onOpenChange={onMobileOpenChange}>
        <DialogContent
          onCloseAutoFocus={(event) => {
            event.preventDefault();
            document.querySelector<HTMLButtonElement>('button[aria-label="Open navigation"]')?.focus();
          }}
          className="fixed top-0 bottom-0 left-0 block h-dvh max-w-xs translate-x-0 translate-y-0 rounded-none border-r p-0 pt-8 sm:max-w-xs">
          <DialogHeader className="sr-only">
            <DialogTitle>Navigation</DialogTitle>
            <DialogDescription>
              Document library, search history and settings
            </DialogDescription>
          </DialogHeader>
          <SidebarContent {...contentProps} mobile />
        </DialogContent>
      </Dialog>
    </>
  );
}
