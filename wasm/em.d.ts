export interface EmLimits {
  readonly artifactBytes: number;
  readonly stdinBytes: number;
  readonly fileBytes: number;
  readonly files: number;
  readonly defaultOutputBytes: number;
  readonly maximumOutputBytes: number;
  readonly defaultTimeoutMs: number;
  readonly maximumTimeoutMs: number;
  readonly maximumInstructions: number;
  readonly maximumClockMs: number;
  readonly breakpoints: number;
  readonly breakpointFileBytes: number;
  readonly frameLocalBytes: number;
}

export declare const EM_LIMITS: EmLimits;
export declare const EM_FILE_NAME: RegExp;
export declare const EM_LOAD_IMAGE_VERSION: number;

export interface EmImageModel {
  word: number;
  pointer: number;
}

export declare function emLoadImageModel(bytes: Uint8Array): EmImageModel | null;

export interface Em64Record {
  kind: 'I' | 'U';
  decimal: string;
}

export declare function encodeEm64Records(records: readonly Em64Record[]): Uint8Array;
export declare function decodeEm64Records(bytes: Uint8Array, kinds: readonly Em64Record['kind'][]): Em64Record[];

export type EmBreakpoint = number | { file: string; line: number };
export type EmStepMode = 'into' | 'over' | 'out';

export interface EmFrameLocals {
  offset: number;
  length: number;
}

export interface EmFrameArguments {
  offset: number;
  length: number;
  extent: number;
}

export interface EmLineStopOptions {
  after?: number;
  breakpoints?: EmBreakpoint[];
  step?: EmStepMode | null;
  frame?: number | null;
  locals?: EmFrameLocals;
  arguments?: EmFrameArguments;
}

export interface NormalizedEmLineStop extends Omit<Required<EmLineStopOptions>, 'locals' | 'arguments'> {
  locals: EmFrameLocals | null;
  arguments?: EmFrameArguments;
}

export declare function lineStopArguments(lineStop: EmLineStopOptions | NormalizedEmLineStop | null | undefined): string[];

export interface EmRunRequest {
  artifact: Uint8Array;
  stdin?: string | Uint8Array;
  args?: string[];
  files?: Record<string, Uint8Array>;
  maxOutputBytes?: number;
  instructionLimit?: number;
  lineStop?: EmLineStopOptions | null;
  clockMs?: number;
}

export declare function normalizeEmRequest(request: EmRunRequest): {
  artifact: Uint8Array;
  model: 'em22' | 'em44';
  stdin: Uint8Array;
  args: string[];
  files: Record<string, Uint8Array>;
  clockMs: number | undefined;
  maxOutputBytes: number;
  instructionLimit: number | null;
  lineStop: NormalizedEmLineStop | null;
};

export interface EmRunOptions {
  timeoutMs?: number;
  signal?: AbortSignal;
  onProgress?: (progress: unknown) => void;
  onStdout?: (bytes: Uint8Array) => void;
}

export interface EmRunResult {
  exitCode: number | null;
  stdout: Uint8Array;
  stderr: Uint8Array;
  files: Record<string, Uint8Array>;
  lineStop: Record<string, unknown> | null;
  [key: string]: unknown;
}

export interface EmSessionCapabilities {
  readonly version: 1;
  readonly deadline: 'wall-clock';
  readonly stdin: 'buffered-eof';
  readonly stdout: 'stream-and-buffer';
  readonly stderr: 'buffered';
  readonly files: 'bounded' | 'disabled' | 'linux-quota-probe';
  readonly clock: 'interpreter-dependent';
}

export declare const EM_SESSION_CAPABILITIES: Readonly<EmSessionCapabilities>;

export interface EmRunner {
  readonly sessionCapabilities: Readonly<EmSessionCapabilities>;
  run(request: EmRunRequest, options?: EmRunOptions): Promise<EmRunResult>;
  probeClock(model: 'em22' | 'em44', options?: Pick<EmRunOptions, 'timeoutMs' | 'signal'>): Promise<boolean>;
  dispose(): void;
}

export interface EmRunnerOptions {
  baseURL?: string | URL;
  timeoutMs?: number;
  expectedManifestSha256?: string;
}

export declare function createEmRunner(options?: EmRunnerOptions): EmRunner;
