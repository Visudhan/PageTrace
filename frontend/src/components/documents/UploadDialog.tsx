import { UploadDropZone } from "@/components/documents/UploadDropZone";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { UploadDocumentResponse } from "@/types/api";

export function UploadDialog({ open, onOpenChange, uploading, onUpload }: {
  open: boolean; onOpenChange: (open: boolean) => void;
  uploading: boolean; onUpload: (file: File) => Promise<UploadDocumentResponse>;
}) {
  return <Dialog open={open} onOpenChange={(next) => { if (!uploading) onOpenChange(next); }}>
    <DialogContent className="sm:max-w-md">
      <DialogHeader>
        <DialogTitle>Upload PDF</DialogTitle>
        <DialogDescription>Text-based PDFs up to 10 MB. Processed locally.</DialogDescription>
      </DialogHeader>
      <UploadDropZone uploading={uploading} onUpload={onUpload} onComplete={() => onOpenChange(false)} />
    </DialogContent>
  </Dialog>;
}
