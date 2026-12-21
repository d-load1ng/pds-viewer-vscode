import * as vscode from 'vscode';

import { readProduct } from './bridge';
import { buildHtml } from './webview';

/** Must match contributes.customEditors in package.json. */
export const VIEW_TYPE = 'pdsViewer.viewer';

/**
 * A read-only editor: the page appears at once, then gets the reader's
 * result. Reading happens here, not in openCustomDocument, which VS Code
 * expects to return quickly.
 */
export class PdsViewerProvider implements vscode.CustomReadonlyEditorProvider {
  constructor(private readonly context: vscode.ExtensionContext) {}

  openCustomDocument(uri: vscode.Uri): vscode.CustomDocument {
    return { uri, dispose: () => {} };
  }

  async resolveCustomEditor(
    document: vscode.CustomDocument,
    panel: vscode.WebviewPanel
  ): Promise<void> {
    const media = vscode.Uri.joinPath(this.context.extensionUri, 'media');
    panel.webview.options = { enableScripts: true, localResourceRoots: [media] };
    panel.webview.html = buildHtml(panel.webview, media);

    // Closing the tab stops the Python process, and nothing is posted to it.
    const closed = new AbortController();
    panel.onDidDispose(() => closed.abort());

    try {
      const payload = await readProduct(this.context, document.uri.fsPath, closed.signal);
      void panel.webview.postMessage({ type: 'data', payload });
    } catch (error) {
      if (closed.signal.aborted) {
        return;
      }
      const message = error instanceof Error ? error.message : String(error);
      void panel.webview.postMessage({ type: 'error', message });
    }
  }
}
