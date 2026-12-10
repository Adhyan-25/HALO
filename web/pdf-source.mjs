import { getDocument, PDFWorker } from "/vendor/halo-pdf/pdf.min.mjs";

const MAX_PAGES = 20;
const FILE_BYTES = 4 * 1024 * 1024;
const TEXT_BYTES = 24576;

// This is a text extractor, not a viewer. It never requests actions, links,
// annotations, fonts, embedded files, OCR, or an operator list from the PDF.
export async function readPDFSource(file, deadline) {
  if (!file.size || file.size > FILE_BYTES) throw new Error("Choose a PDF up to 4 MB.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (new TextDecoder().decode(bytes.subarray(0, 5)) !== "%PDF-")
    throw new Error("Choose a readable text PDF.");
  const remaining = deadline - performance.now();
  if (remaining <= 0) throw new Error("PDF processing timed out. Try a smaller selection.");
  // An explicit worker port means PDF.js cannot silently parse on the UI thread.
  const port = new Worker("/vendor/halo-pdf/pdf.worker.min.mjs", { type: "module" });
  let task, timer;
  const encoder = new TextEncoder();
  let total = 0;
  try {
    const worker = new PDFWorker({ port });
    const limit = new Promise((_, reject) => {
      timer = setTimeout(() => reject(new Error("PDF processing timed out. Try a smaller selection.")), remaining);
      port.addEventListener("error", () => reject(new Error("The local PDF reader could not start.")), { once: true });
    });
    const read = async () => {
      task = getDocument({
        data: bytes, worker, isEvalSupported: false, useWorkerFetch: false, useWasm: false,
        disableFontFace: true, useSystemFonts: false, enableXfa: false, stopAtErrors: true,
        disableRange: true, disableStream: true, disableAutoFetch: true, verbosity: 0,
      });
      let pdf;
      try { pdf = await task.promise; }
      catch { throw new Error("This PDF is unreadable or password-protected. Use an unlocked text PDF."); }
      if (pdf.numPages > MAX_PAGES) throw new Error("Choose a PDF with up to 20 pages.");
      const pages = [];
      for (let pageNumber = 1; pageNumber <= pdf.numPages; pageNumber++) {
        const page = await pdf.getPage(pageNumber);
        const reader = page.streamTextContent().getReader();
        let contents = "";
        try {
          while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            for (const item of value.items) {
              if (typeof item.str !== "string") continue;
              if (item.str.length + 1 > TEXT_BYTES - total)
                throw new Error("The PDF has too much text. Choose an extract of up to 24 KB.");
              const piece = item.str + (item.hasEOL ? "\n" : " ");
              total += encoder.encode(piece).byteLength;
              if (total > TEXT_BYTES) throw new Error("The PDF has too much text. Choose an extract of up to 24 KB.");
              contents += piece;
            }
          }
        } finally { reader.releaseLock(); }
        if (contents.trim()) pages.push({ page: pageNumber, contents });
      }
      if (!pages.length) throw new Error("No searchable text was found. Scanned PDFs need OCR before attaching.");
      return pages;
    };
    return await Promise.race([read(), limit]);
  } finally {
    clearTimeout(timer);
    if (task) void task.destroy().catch(() => {});
    port.terminate();
  }
}
