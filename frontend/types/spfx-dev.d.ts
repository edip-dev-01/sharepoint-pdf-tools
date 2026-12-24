/** Narrow compile-only contracts. NOT an SPFx runtime or SDK compatibility proof. */
declare module '@microsoft/sp-listview-extensibility' {
  export interface RowAccessor { getValueByName(name: string): unknown; }
  export interface IListViewCommandSetExecuteEventParameters { itemId: string; selectedRows: ReadonlyArray<RowAccessor>; }
  export interface IListViewCommandSetListViewUpdatedParameters { selectedRows: ReadonlyArray<RowAccessor>; }
  export abstract class BaseListViewCommandSet<T> {
    protected properties: T;
    protected tryGetCommand(id: string): { visible: boolean } | undefined;
    public onInit(): Promise<void>;
    public onListViewUpdated(event: IListViewCommandSetListViewUpdatedParameters): void;
    public abstract onExecute(event: IListViewCommandSetExecuteEventParameters): void;
  }
}
