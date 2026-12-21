// Runs python/pds_bridge.py on one product and returns the JSON it prints.
// The fields of that JSON are listed at the top of pds_bridge.py.
import * as cp from 'child_process';
import * as path from 'path';
import * as vscode from 'vscode';

/** Previews travel as base64 inside the JSON, so the 1 MB default is too small. */
const MAX_OUTPUT_BYTES = 512 * 1024 * 1024;
const MIN_TIMEOUT_SECONDS = 5;

/**
 * Read one product. Rejects when Python could not run or gave no JSON;
 * a problem the reader handled comes back as JSON with ok: false.
 * Aborting the signal stops the Python process.
 */
export function readProduct(
  context: vscode.ExtensionContext,
  filePath: string,
  signal: AbortSignal
): Promise<unknown> {
  const config = vscode.workspace.getConfiguration('pdsViewer');
  const python = (config.get<string>('pythonPath') ?? '').trim() || defaultPython();
  const seconds = config.get<number>('timeoutSeconds') ?? 120;
  const timeout = Math.max(MIN_TIMEOUT_SECONDS, seconds) * 1000;
  const script = context.asAbsolutePath(path.join('python', 'pds_bridge.py'));

  return new Promise((resolve, reject) => {
    const options = { maxBuffer: MAX_OUTPUT_BYTES, timeout, signal };
    cp.execFile(python, [script, filePath], options, (error, stdout, stderr) => {
      // A handled failure is printed as JSON too, so stdout wins when present.
      if (error && !stdout) {
        reject(new Error(describeFailure(python, error, stderr)));
        return;
      }
      try {
        resolve(JSON.parse(stdout));
      } catch {
        reject(new Error(`The Python bridge returned invalid JSON.\n${stderr}`));
      }
    });
  });
}

function defaultPython(): string {
  return process.platform === 'win32' ? 'python' : 'python3';
}

/** Names the two failures that have an obvious fix and passes the rest through. */
function describeFailure(python: string, error: cp.ExecFileException, stderr: string): string {
  if (error.code === 'ENOENT') {
    return (
      `Python interpreter not found: "${python}".\n` +
      'Set "pdsViewer.pythonPath" in Settings to an interpreter that has ' +
      'the bridge dependencies installed:  pip install pdr pillow astropy'
    );
  }
  if (error.killed) {
    return (
      'The Python bridge timed out. Large products can be slow to read; ' +
      'raise "pdsViewer.timeoutSeconds" in Settings.'
    );
  }
  return stderr || error.message;
}
