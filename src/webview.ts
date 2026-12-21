import * as vscode from 'vscode';

/**
 * The page shell. media/viewer.js draws everything once the extension
 * posts the reader's result. Scripts and styles may come only from the
 * extension's media folder, and images only as data: URIs.
 */
export function buildHtml(webview: vscode.Webview, media: vscode.Uri): string {
  const asset = (name: string) => webview.asWebviewUri(vscode.Uri.joinPath(media, name));
  const policy = [
    "default-src 'none'",
    'img-src data:',
    `style-src ${webview.cspSource}`,
    `script-src ${webview.cspSource}`,
  ].join('; ');

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta http-equiv="Content-Security-Policy" content="${policy}">
<link rel="stylesheet" href="${asset('viewer.css')}">
<title>PDS Viewer</title>
</head>
<body>
<main id="app"><p class="status">Reading the product</p></main>
<script type="module" src="${asset('viewer.js')}"></script>
</body>
</html>`;
}
