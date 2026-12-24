import { BaseListViewCommandSet, IListViewCommandSetExecuteEventParameters, IListViewCommandSetListViewUpdatedParameters, RowAccessor } from '@microsoft/sp-listview-extensibility';
import { SelectedFile, runOperation } from '../../workflow';

export function selectedFile(row: RowAccessor): SelectedFile {
  const id = row.getValueByName('ID');
  const name = row.getValueByName('FileLeafRef');
  const kind = row.getValueByName('FSObjType');
  return {
    id: typeof id === 'number' && Number.isSafeInteger(id) && id > 0 ? String(id) : typeof id === 'string' && /^[1-9][0-9]*$/.test(id) ? id : '',
    name: typeof name === 'string' ? name : '',
    kind: kind === 0 || kind === '0' ? 'file' : kind === 1 || kind === '1' ? 'folder' : 'unknown'
  };
}
/** Development adapter only: browser dialogs, mock workflow, no service credentials. */
export default class PdfToolsCommandSet extends BaseListViewCommandSet<Record<string, never>> {
  private busy = false;
  public override onListViewUpdated(event: IListViewCommandSetListViewUpdatedParameters): void {
    for (const id of ['PDF', 'GREYSCALE']) {
      const command = this.tryGetCommand(id);
      if (command) command.visible = event.selectedRows.length > 0;
    }
  }
  public override onExecute(event: IListViewCommandSetExecuteEventParameters): void {
    if (event.itemId !== 'PDF' && event.itemId !== 'GREYSCALE') return;
    if (this.busy) { window.alert('A demo batch is already running.'); return; }
    const operation = event.itemId;
    const files = event.selectedRows.map(selectedFile);
    if (!files.length) { window.alert('Select at least one file.'); return; }
    this.busy = true;
    void runOperation(operation, files, async model => window.confirm(
      model.warning + '\n\n' + model.operation + ': ' + model.files.length + ' eligible file(s).\n' +
      model.files.map(file => file.name).join('\n') + '\n\nContinue this mock batch?'
    )).then(outcomes => {
      // Text-only browser dialog: filenames are never interpreted as markup or logged.
      window.alert('DEVELOPMENT MOCK — per-file outcomes\n\n' + outcomes.map(outcome =>
        outcome.file.name + ': ' + outcome.status + ' — ' + outcome.message).join('\n'));
    }).catch(() => window.alert('Demo unavailable; no conversion or write was performed.'))
      .finally(() => { this.busy = false; });
  }
}
