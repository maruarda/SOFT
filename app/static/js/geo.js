/* Localização opcional do racha (RA02).
   Só pede permissão depois que a pessoa clica no botão. Recusa ou erro não impedem criar o racha.
   Precisão reduzida a 3 casas (~100 m) já no navegador; o servidor valida e arredonda de novo. */
(function () {
  "use strict";

  var botao = document.getElementById("usar-localizacao");
  var remover = document.getElementById("remover-localizacao");
  var status = document.getElementById("status-localizacao");
  var lat = document.getElementById("latitude");
  var lng = document.getElementById("longitude");
  if (!botao || !lat || !lng || !status) { return; }
  if (!("geolocation" in navigator)) {
    status.textContent = "Seu navegador não oferece localização. O racha pode ser criado sem ela.";
    return;
  }

  function mostrar() {
    var tem = lat.value !== "" && lng.value !== "";
    status.textContent = tem
      ? "Localização anexada: " + lat.value + ", " + lng.value + " (aproximada)."
      : "Nenhuma localização anexada.";
    remover.hidden = !tem;
  }

  botao.hidden = false;
  botao.addEventListener("click", function () {
    status.textContent = "Pedindo permissão ao navegador…";
    navigator.geolocation.getCurrentPosition(
      function (pos) {
        lat.value = pos.coords.latitude.toFixed(3);
        lng.value = pos.coords.longitude.toFixed(3);
        mostrar();
      },
      function () {
        lat.value = "";
        lng.value = "";
        mostrar();
        status.textContent = "Não foi possível obter a localização. Tudo bem: o racha pode ser criado sem ela.";
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 }
    );
  });
  remover.addEventListener("click", function () {
    lat.value = "";
    lng.value = "";
    mostrar();
  });
  mostrar();
})();
