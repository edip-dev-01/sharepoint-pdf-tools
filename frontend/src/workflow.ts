export type Operation = 'PDF' | 'GREYSCALE';
export interface SelectedFile { readonly id: string; readonly name: string; readonly kind: 'file' | 'folder' | 'unknown'; }
export type Status = 'blocked' | 'cancelled' | 'mock-only' | 'error';
export interface Outcome { readonly file: SelectedFile; readonly status: Status; readonly message: string; }
export interface Confirmation { readonly operation: Operation; readonly files: ReadonlyArray<SelectedFile>; readonly warning: string; }
export interface MockTransport { readonly mode: 'mock'; simulate(file: SelectedFile, operation: Operation): Promise<void>; }
export const mockTransport: MockTransport = { mode: 'mock', async simulate(): Promise<void> { /* No network, file I/O, policy authorization or conversion. */ } };
export const warning = 'DEVELOPMENT MOCK: no files will be read, converted or written. Originals remain unchanged. This is not a policy approval.';
export const maxSelection = 100;
export function validate(file: SelectedFile, operation: Operation): string | undefined {
  if (file.kind !== 'file') return 'Folders and unknown item types are not supported.';
  if (!file.id || !file.name) return 'Required item metadata is missing.';
  const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
  if (operation === 'GREYSCALE' && extension !== '.pdf') return 'Greyscale requires a PDF input.';
  if (operation === 'PDF' && !['.docx', '.xlsx', '.pptx', '.msg'].includes(extension)) return 'Input extension is not in the PDF demo allowlist.';
  return undefined;
}
/** UI eligibility only. Authoritative backend policy checks remain mandatory and unimplemented. */
export async function runOperation(operation: Operation, selection: ReadonlyArray<SelectedFile>, confirm: (model: Confirmation) => Promise<boolean>, transport: MockTransport = mockTransport): Promise<Outcome[]> {
  if (operation !== 'PDF' && operation !== 'GREYSCALE') throw new Error('Unknown command.');
  // Snapshot selection before awaiting confirmation; never follow subsequent UI changes.
  const files = selection.map(file => Object.freeze({ ...file }));
  const reasons = files.map(file => validate(file, operation));
  if (files.length > maxSelection) return files.map(file => ({ file, status: 'blocked', message: 'Select at most 100 items.' }));
  if (transport.mode !== 'mock') throw new Error('Only mock transport is enabled.');
  const eligible = files.filter((_, index) => reasons[index] === undefined);
  let accepted = false;
  let confirmationFailed = false;
  if (eligible.length > 0) {
    try { accepted = await confirm({ operation, files: Object.freeze(eligible), warning }); }
    catch { confirmationFailed = true; }
  }
  const outcomes: Outcome[] = [];
  for (const [index, file] of files.entries()) {
    const reason = reasons[index];
    if (reason) outcomes.push({ file, status: 'blocked', message: reason });
    else if (confirmationFailed) outcomes.push({ file, status: 'error', message: 'Confirmation unavailable; no action taken.' });
    else if (!accepted) outcomes.push({ file, status: 'cancelled', message: 'Cancelled; no action taken.' });
    else {
      try {
        await transport.simulate(file, operation);
        outcomes.push({ file, status: 'mock-only', message: 'Demo completed only. No conversion, policy approval or output file.' });
      } catch {
        outcomes.push({ file, status: 'error', message: 'Mock simulation failed; no output file created.' });
      }
    }
  }
  return outcomes;
}
