/* Prévia do rateio no formulário de item (IT04).
   Apenas exibição: o servidor recalcula tudo ao salvar (SE02).
   Mesma regra de app/services/split.py: divisão igual; centavos que sobram vão para os menores IDs.
   Usa só textContent e createElement: nomes nunca são interpretados como HTML (SE04). */
(function () {
  "use strict";

  var form = document.getElementById("form-item");
  var caixa = document.getElementById("previa-rateio");
  if (!form || !caixa) { return; }

  var campoValor = document.getElementById("valor");
  var lista = document.getElementById("previa-lista");
  var aviso = document.getElementById("previa-aviso");
  var formato = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
  var VALOR = /^\d{1,6}([.,]\d{1,2})?$/;

  function centavos(texto) {
    var bruto = (texto || "").trim();
    if (!VALOR.test(bruto)) { return null; }
    var partes = bruto.replace(",", ".").split(".");
    var inteiro = parseInt(partes[0], 10);
    var fracao = partes[1] ? parseInt((partes[1] + "0").slice(0, 2), 10) : 0;
    return inteiro * 100 + fracao;
  }

  function marcados() {
    var caixas = form.querySelectorAll('input[name="participants"]:checked');
    return Array.prototype.map.call(caixas, function (c) {
      return { id: parseInt(c.value, 10), nome: c.getAttribute("data-nome") || c.value };
    }).sort(function (a, b) { return a.id - b.id; });
  }

  function atualizar() {
    var total = centavos(campoValor ? campoValor.value : "");
    var pessoas = marcados();
    lista.textContent = "";
    caixa.hidden = false;

    if (total === null || total <= 0) {
      aviso.textContent = "Informe um valor como 25,90 para ver a divisão.";
      return;
    }
    if (pessoas.length === 0) {
      aviso.textContent = "Marque quem divide o item.";
      return;
    }
    if (total < pessoas.length) {
      aviso.textContent = "O valor precisa ser de pelo menos R$ 0,01 por pessoa.";
      return;
    }

    var base = Math.floor(total / pessoas.length);
    var sobra = total % pessoas.length;
    pessoas.forEach(function (pessoa, indice) {
      var cota = base + (indice < sobra ? 1 : 0);
      var li = document.createElement("li");
      li.className = "list-row list-row-static";
      var nome = document.createElement("span");
      nome.className = "list-row-main";
      nome.textContent = pessoa.nome;
      var valor = document.createElement("span");
      valor.className = "money";
      valor.textContent = formato.format(cota / 100);
      li.appendChild(nome);
      li.appendChild(valor);
      lista.appendChild(li);
    });
    aviso.textContent = "Total conferido: " + formato.format(total / 100) + ".";
  }

  form.addEventListener("input", atualizar);
  form.addEventListener("change", atualizar);
  atualizar();
})();
