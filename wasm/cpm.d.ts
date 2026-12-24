export interface CpmLimits {
  readonly artifactBytes: number;
  readonly stdinBytes: number;
  readonly fileBytes: number;
  readonly files: number;
  readonly defaultSteps: number;
  readonly maximumSteps: number;
  readonly defaultOutputBytes: number;
  readonly maximumOutputBytes: number;
  readonly defaultTimeoutMs: number;
  readonly maximumTimeoutMs: number;
}

export declare const CPM_LIMITS: CpmLimits;

export interface CpmRunRequest {
  artifact: Uint8Array;
  stdin?: string | Uint8Array;
  args?: string[];
  files?: Record<string, Uint8Array>;
  maxSteps?: number;
  maxOutputBytes?: number;
}

export interface CpmRunOptions {
  timeoutMs?: number;
  signal?: AbortSignal;
  onProgress?: (progress: unknown) => void;
}

export interface CpmRunResult {
  exitCode: number;
  stdout: Uint8Array;
  stderr: Uint8Array;
  files: Record<string, Uint8Array>;
  [key: string]: unknown;
}

export interface CpmRunner {
  run(request: CpmRunRequest, options?: CpmRunOptions): Promise<CpmRunResult>;
  dispose(): void;
}

export interface CpmRunnerOptions {
  baseURL?: string | URL;
  timeoutMs?: number;
}

export declare function createCpmRunner(options?: CpmRunnerOptions): CpmRunner;
