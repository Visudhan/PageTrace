import type { ReactNode } from "react";
import { ExampleQuestionList } from "@/components/search/ExampleQuestionList";
import { UploadDropZone } from "@/components/documents/UploadDropZone";
import type { UploadDocumentResponse } from "@/types/api";

export function WelcomeState({ hasDocuments, onSelectExample, children, uploading, onUpload }: {
  hasDocuments: boolean; onSelectExample: (question: string) => void;
  children: ReactNode; uploading: boolean;
  onUpload: (file: File) => Promise<UploadDocumentResponse>;
}) {
  return <section className="mx-auto w-full max-w-2xl space-y-6" aria-label="Welcome">
    <div className="space-y-3 text-center">
      <p className="text-xs font-medium uppercase tracking-widest text-primary">Your documents, connected</p>
      <h1 className="text-2xl font-semibold tracking-tight sm:text-4xl">Find the passage you need.</h1>
      <p className="mx-auto max-w-md text-sm leading-6 text-muted-foreground">
        Search your PDFs. Follow every result to its source.
      </p>
    </div>
    {children}
    {hasDocuments ? <div className="space-y-3">
      <h2 className="text-center text-xs font-medium text-muted-foreground">Try a suggested search</h2>
      <ExampleQuestionList onSelect={onSelectExample} />
    </div> : <UploadDropZone uploading={uploading} onUpload={onUpload} />}
  </section>;
}
