export type OfflineState = 'unsupported' | 'available' | 'ready' | 'update-ready' | 'failed';

export interface OfflineStatus {
  state: OfflineState;
  scope?: string;
  message?: string;
  version?: string;
  [key: string]: unknown;
}

export interface OfflineProgressEvent {
  type?: 'ack-offline-progress';
  version?: string;
  phase: string;
  completed?: number;
  total?: number;
  bytes?: number;
  message?: string;
}

export interface OfflineStatusOptions {
  baseURL?: string | URL;
}

export interface OfflineInstallOptions {
  baseURL?: string | URL;
  onProgress?: (event: OfflineProgressEvent) => void;
  timeoutMs?: number;
}

export declare function getOfflineCompilerStatus(options?: OfflineStatusOptions): Promise<OfflineStatus>;
export declare function installOfflineCompiler(options?: OfflineInstallOptions): Promise<OfflineStatus>;
