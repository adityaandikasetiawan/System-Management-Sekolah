// Redirect to the backend-served workspace, regardless of how this file was opened.
(function () {
  var loc = window.location;
  if (loc.protocol === 'file:' || loc.port === '3000') {
    window.location.replace('http://' + loc.hostname + ':8000/site/workspace-v09');
  } else if (!loc.pathname.startsWith('/site/')) {
    window.location.replace('/site/workspace-v09');
  } else {
    window.location.replace('/site/workspace-v09');
  }
})();
