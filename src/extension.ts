// Registers the PDS Viewer and its "Open in PDS Viewer" command. editor.ts
// fills a tab, bridge.ts runs the Python reader, webview.ts builds the page.
import * as vscode from 'vscode';

import { PdsViewerProvider, VIEW_TYPE } from './editor';

export function activate(context: vscode.ExtensionContext): void {
  context.subscriptions.push(
    vscode.window.registerCustomEditorProvider(VIEW_TYPE, new PdsViewerProvider(context), {
      // Keep the page when its tab is hidden, so the product is not read again.
      webviewOptions: { retainContextWhenHidden: true },
    }),
    // From the Explorer's menu VS Code passes the file; from the editor's
    // title bar or the Command Palette, the open file is used.
    vscode.commands.registerCommand('pdsViewer.open', (uri?: vscode.Uri) => {
      const target = uri ?? vscode.window.activeTextEditor?.document.uri;
      if (target) {
        void vscode.commands.executeCommand('vscode.openWith', target, VIEW_TYPE);
      }
    })
  );
}
