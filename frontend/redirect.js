/**
 * redirect.js — Entry point redirect for index.html
 * Sends any direct access to the backend-served workspace, regardless of origin.
 */

(function redirect() {
  const { protocol, hostname, port } = location;

  // If opened from file:// or the wrong port, go to backend
  const isBackend = port === '8000' || (protocol === 'https:' && port === '');
  const target = isBackend
    ? '/site/workspace-v09'
    : `${protocol}//${hostname}:8000/site/workspace-v09`;

  window.location.replace(target);
}());
