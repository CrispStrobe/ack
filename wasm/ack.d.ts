export type AckSourceLanguage =
  | 'c'
  | 'pascal'
  | 'modula2'
  | 'basic'
  | 'fortran'
  | 'occam'
  | 'algol68';

export type AckLanguage = AckSourceLanguage | 'em';
export type AckExternalEmModel = 'em22' | 'em44';
export type AckExternalEmRuntime = 'c';
export type AckOptimizationLevel = 0 | 1;
export type AckDefineValue = string | number | boolean | null | undefined;

export interface AckExternalEmSpec {
  readonly suffixes: readonly ['.e', '.k'];
  readonly models: Readonly<{
    em22: Readonly<{ word: 2; pointer: 2; targets: readonly string[] }>;
    em44: Readonly<{ word: 4; pointer: 4; targets: readonly string[] }>;
  }>;
  readonly runtimes: readonly AckExternalEmRuntime[];
  readonly targets: readonly string[];
}

export declare const EXTERNAL_EM: AckExternalEmSpec;

export declare function readableEmModel(bytes: Uint8Array): [number, number] | null;

export interface AckProviderSpec {
  schemaVersion?: 1;
  id: string;
  model?: string;
  sources: string[];
}

export interface AckCompileRequest {
  files: Record<string, string | Uint8Array>;
  entrypoints?: string[];
  language?: AckLanguage;
  target?: string;
  output?: string;
  optimize?: AckOptimizationLevel;
  defines?: Record<string, AckDefineValue>;
  model?: AckExternalEmModel;
  runtime?: AckExternalEmRuntime;
  pascalProvider?: AckProviderSpec;
  circuitProvider?: AckProviderSpec;
  lineNumbers?: boolean;
  debugSymbols?: boolean;
}

export interface AckProgressEvent {
  stage: string;
  detail?: string;
  [key: string]: unknown;
}

export interface AckCompileOptions {
  timeoutMs?: number;
  signal?: AbortSignal;
  onProgress?: (progress: AckProgressEvent) => void;
}

export interface AckCompileResult {
  ok: boolean;
  target: string;
  language: AckLanguage;
  output?: string;
  artifact?: Uint8Array;
  stdout: string;
  stderr: string;
  diagnostics?: unknown[];
  debugSymbols?: unknown;
  [key: string]: unknown;
}

export interface AckCompiler {
  compile(request: AckCompileRequest, options?: AckCompileOptions): Promise<AckCompileResult>;
  dispose(): void;
}

export interface AckCompilerOptions {
  baseURL?: string | URL;
  timeoutMs?: number;
}

export interface AckPackageLoadOptions {
  baseURL?: string | URL;
  timeoutMs?: number;
  signal?: AbortSignal;
}

export interface AckPreloadOptions extends AckPackageLoadOptions {
  target?: string;
}

export interface AckTargetDetail {
  label: string;
  languages: AckLanguage[];
  extension: string;
  optimization: AckOptimizationLevel[];
  maxArtifactBytes: number;
  runner: 'cpm' | 'em' | null;
  stages: string[];
  note?: string;
  languageProfiles?: Record<string, string>;
  pascalConsoleProfile?: string;
  dataModel?: Record<string, unknown> | null;
}

export interface AckCompilerCapabilities {
  profile?: string;
  languages: AckLanguage[];
  targets: string[];
  optimization: AckOptimizationLevel[];
  targetDetails: Record<string, AckTargetDetail>;
  [key: string]: unknown;
}

export interface AckCompilerManifest {
  schemaVersion: number;
  driver: Record<string, unknown>;
  stages: Record<string, unknown>;
  capabilities: AckCompilerCapabilities;
  filesystemInventory?: unknown[];
  runner?: Record<string, unknown>;
  [key: string]: unknown;
}

export declare function createCompiler(options?: AckCompilerOptions): AckCompiler;
export declare function getCompilerCapabilities(options?: { baseURL?: string | URL }): Promise<AckCompilerCapabilities>;
export declare function getCompilerManifest(options?: AckPackageLoadOptions): Promise<AckCompilerManifest>;
export declare function preloadCompiler(options?: AckPreloadOptions): Promise<unknown>;
