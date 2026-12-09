// Contador de uso anónimo (Supabase, solo inserta: herramienta + evento + fecha). Sin datos personales.
(function () {
  var URL = 'https://pnjglzuxsyahxcbgjwvq.supabase.co';
  var KEY = 'sb_publishable_f3roew_gvKiClDkdKYieYg_d0_7fWUk';
  var H = { apikey: KEY, Authorization: 'Bearer ' + KEY, 'Content-Type': 'application/json' };
  var enviados = {};
  window.registrar = function (herramienta, evento) {
    var k = herramienta + ':' + evento;
    if (evento !== 'compartir' && enviados[k]) return; // 1 vez por visita
    enviados[k] = 1;
    try {
      fetch(URL + '/rest/v1/uso_herramientas', {
        method: 'POST', headers: Object.assign({ Prefer: 'return=minimal' }, H),
        body: JSON.stringify({ herramienta: herramienta, evento: evento }), keepalive: true
      }).catch(function () {});
    } catch (e) {}
  };
  window.conteos = function () {
    return fetch(URL + '/rest/v1/rpc/conteo_herramientas', { method: 'POST', headers: H, body: '{}' })
      .then(function (r) { return r.ok ? r.json() : []; }).catch(function () { return []; });
  };
  window.compartirWA = function (herramienta, texto) {
    registrar(herramienta, 'compartir');
    window.open('https://wa.me/?text=' + encodeURIComponent(texto), '_blank');
  };
  var h = document.body && document.body.dataset.herramienta;
  if (h) registrar(h, 'visita');
})();
