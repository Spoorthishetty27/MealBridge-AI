// Fills latitude/longitude inputs from the browser's location.
function useMyLocation(latId, lngId) {
  if (!navigator.geolocation) { alert("Location is not supported in this browser."); return; }
  navigator.geolocation.getCurrentPosition(
    p => { document.getElementById(latId).value = p.coords.latitude.toFixed(5);
           document.getElementById(lngId).value = p.coords.longitude.toFixed(5); },
    () => alert("Could not get location. Type latitude and longitude manually."));
}
function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}