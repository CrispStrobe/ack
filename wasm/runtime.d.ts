import type {
  AckCompileRequest,
  AckCompileResult,
  AckCompilerCapabilities,
  AckCompilerManifest,
  AckProgressEvent,
} from './ack.d.ts';

export declare function verifyDataModelFiles(
  filesystem: Record<string, unknown>,
  model: Record<string, unknown>,
): Promise<void>;

export declare function compilerCapabilities(manifest: AckCompilerManifest): AckCompilerCapabilities;
export declare function readCompilerCapabilities(base: string | URL): Promise<AckCompilerCapabilities>;
export declare function readCompilerManifest(
  base: string | URL,
  options?: { signal?: AbortSignal },
): Promise<AckCompilerManifest>;
export declare function preloadCompilerResources(
  base: string | URL,
  target?: string,
  options?: { signal?: AbortSignal },
): Promise<unknown>;
export declare function decodeBase64(data: string): Uint8Array;
export declare function runCompilation(
  base: string | URL,
  request: AckCompileRequest,
  onProgress?: (progress: AckProgressEvent) => void,
): Promise<AckCompileResult>;
