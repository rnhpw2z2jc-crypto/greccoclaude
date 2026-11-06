/**
 * SIGARM — Ventana de Afectaciones (multi-equipo)
 *
 * - Fila por equipo: Tipo de Equipo -> búsqueda de N° de Serie / Lote con
 *   autocompletado (filtra por modelo, marca, N/S o lote) vía AJAX.
 * - Botón "+ Agregar otro equipo" para registrar varios ítems.
 * - Placas Balísticas: se asignan por par (delantera + posterior), cada una
 *   con su N° de Serie INDEPENDIENTE; al elegir "Placa Balística" se agrega
 *   automáticamente la segunda fila.
 * - Las filas vacías se omiten al enviar el formulario.
 */
document.addEventListener("DOMContentLoaded", function () {
  var contenedor = document.getElementById("items-contenedor");
  var btnAgregar = document.getElementById("btn-agregar");
  var contador = document.getElementById("items-contador");
  var formulario = document.getElementById("form-nueva-afectacion");

  if (!contenedor) return;

  function esPlaca(nombre) {
    return (nombre || "").toLowerCase().indexOf("placa") !== -1;
  }

  function obtenerFilas() {
    return Array.prototype.slice.call(contenedor.querySelectorAll("[data-fila]"));
  }

  function actualizarContador() {
    if (contador) contador.textContent = obtenerFilas().length + " ítem(s)";
  }

  function escapar(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
    });
  }

  function nombreTipo(fila) {
    var sel = fila.querySelector(".af-tipo");
    if (!sel || !sel.value) return "";
    return sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].text : "";
  }

  function esLoteFila(fila) {
    var sel = fila.querySelector(".af-tipo");
    if (!sel || !sel.selectedOptions || !sel.selectedOptions[0]) return false;
    return sel.selectedOptions[0].getAttribute("data-requiere-serie") === "0";
  }

  function reetiquetarPlacas() {
    var enPar = false;
    obtenerFilas().forEach(function (fila) {
      var badge = fila.querySelector("[data-badge]");
      if (!badge) return;
      var placa = esPlaca(nombreTipo(fila));
      badge.textContent = "";
      badge.className = "af-badge";
      if (placa) {
        badge.textContent = enPar ? "PLACA POSTERIOR" : "PLACA DELANTERA";
        badge.className = "af-badge is-placa";
        enPar = !enPar;
      } else {
        enPar = false;
      }
    });
  }

  /** Filtra opciones cargadas por texto libre (modelo, marca, N/S, lote). */
  function encontrarCoincidencias(items, q) {
    q = (q || "").trim().toLowerCase();
    if (!q) return items.slice(0, 30);
    return items.filter(function (item) {
      var texto = (item.tipo + " " + item.modelo + " " + item.marca + " " +
        item.numero_serie + " " + item.lote_codigo + " " + item.texto).toLowerCase();
      return texto.indexOf(q) !== -1;
    }).slice(0, 30);
  }

  function pintarOpciones(fila, items, q) {
    var lista = fila.querySelector(".af-equipo-list");
    var busqueda = fila.querySelector(".af-equipo-buscar");
    var oculto = fila.querySelector(".af-equipo-hidden");
    if (!lista) return;

    lista.innerHTML = "";

    if (!items.length) {
      var v = document.createElement("div");
      v.className = "af-equipo-item";
      v.textContent = "No hay equipamiento disponible de este tipo";
      v.style.color = "#9ca3af";
      v.style.cursor = "default";
      lista.appendChild(v);
      lista.classList.add("is-open");
      return;
    }

    var coincidencias = encontrarCoincidencias(items, q);
    if (!coincidencias.length) {
      var sin = document.createElement("div");
      sin.className = "af-equipo-item";
      sin.textContent = "Sin coincidencias para \"" + q + "\"";
      sin.style.color = "#9ca3af";
      sin.style.cursor = "default";
      lista.appendChild(sin);
      lista.classList.add("is-open");
      return;
    }

    coincidencias.forEach(function (item) {
      var a = document.createElement("a");
      a.href = "javascript:void(0)";
      a.className = "af-equipo-item";
      a.innerHTML =
        '<span class="eq-modelo">' + escapar(item.modelo) + "</span>" +
        (item.marca ? ' <span style="color:#2563eb">' + escapar(item.marca) + "</span>" : "") +
        ' <span class="eq-serie">' +
        (item.numero_serie ? "S/N " + escapar(item.numero_serie) : "Lote " + escapar(item.lote_codigo || "—")) +
        (item.stock_etiqueta ? " · " + escapar(item.stock_etiqueta) : "") +
        "</span>";
      a.addEventListener("click", function () {
        oculto.value = item.id;
        busqueda.value =
          (item.numero_serie ? escapar(item.numero_serie) : "Lote " + escapar(item.lote_codigo || "")) +
          " — " + escapar(item.modelo) +
          (item.marca ? " (" + escapar(item.marca) + ")" : "");
        lista.innerHTML = "";
        lista.classList.remove("is-open");
        fila.dataset.equipo = item.id;
      });
      lista.appendChild(a);
    });

    lista.classList.add("is-open");
  }

  function cargarEquipos(fila, tipoId, preseleccionado) {
    var buscar = fila.querySelector(".af-equipo-buscar");
    var oculto = fila.querySelector(".af-equipo-hidden");
    var lista = fila.querySelector(".af-equipo-list");
    var inputCantidad = fila.querySelector(".af-cantidad");

    var lote = esLoteFila(fila);
    if (fila.classList) fila.classList.toggle("is-lote", lote);
    if (inputCantidad) inputCantidad.value = lote ? (inputCantidad.value || 1) : 1;

    if (oculto) {
      fila.dataset.equipo = "";
      oculto.value = "";
    }
    if (buscar) buscar.value = "";
    if (lista) { lista.innerHTML = ""; lista.classList.remove("is-open"); }

    if (!tipoId) return;

    buscar.placeholder = "Cargando equipos…";

    fetch("/admin/afectaciones/afectacion/equipamiento-por-tipo/" + tipoId + "/", {
      headers: { "X-Requested-With": "XMLHttpRequest" },
    })
      .then(function (respuesta) {
        if (!respuesta.ok) throw new Error("HTTP " + respuesta.status);
        return respuesta.json();
      })
      .then(function (data) {
        var items = data.resultados || [];
        fila._equipos = items;
        buscar.placeholder = "Escriba modelo, marca o N/S…";
        if (preseleccionado) {
          var elegido = items.filter(function (i) {
            return String(i.id) === String(preseleccionado);
          })[0];
          if (elegido) {
            oculto.value = elegido.id;
            buscar.value = (elegido.numero_serie
              ? escapar(elegido.numero_serie)
              : "Lote " + escapar(elegido.lote_codigo || "")) + " — " + escapar(elegido.modelo);
            fila.dataset.equipo = elegido.id;
          }
        } else if (document.activeElement === buscar || buscar.value.trim() === "") {
          // Auto-mostrar las sugerencias del tipo recién elegido.
          pintarOpciones(fila, items, "");
        }
      })
      .catch(function () {
        buscar.placeholder = "Error al cargar. Intente de nuevo.";
      });
  }

  function nuevaFila() {
    var filas = obtenerFilas();
    var origen = filas[0] || contenedor.querySelector(".af-fila");
    if (!origen) return null;

    var clon = origen.cloneNode(true);
    clon.removeAttribute("data-tipo");
    clon.removeAttribute("data-auto");
    clon.removeAttribute("data-equipo");
    clon.classList.remove("is-lote");
    clon._equipos = [];

    var tipo = clon.querySelector(".af-tipo");
    tipo.value = "";
    var buscar = clon.querySelector(".af-equipo-buscar");
    var oculto = clon.querySelector(".af-equipo-hidden");
    var lista = clon.querySelector(".af-equipo-list");
    if (buscar) buscar.value = "";
    if (oculto) oculto.value = "";
    if (lista) { lista.innerHTML = ""; lista.classList.remove("is-open"); }
    var cantidad = clon.querySelector(".af-cantidad");
    if (cantidad) cantidad.value = 1;
    var badge = clon.querySelector("[data-badge]");
    if (badge) badge.className = "af-badge";

    contenedor.appendChild(clon);
    enlazarFila(clon);
    actualizarContador();
    reetiquetarPlacas();
    return clon;
  }

  function manejarPlacas(fila) {
    var esAuto = fila.getAttribute("data-auto") === "1";
    var filas = obtenerFilas();
    var idx = filas.indexOf(fila);
    var siguiente = filas[idx + 1];

    if (esAuto) {
      reetiquetarPlacas();
      return;
    }

    if (esPlaca(nombreTipo(fila))) {
      var siguienteConTipo = siguiente && !!siguiente.querySelector(".af-tipo").value;
      if (idx === filas.length - 1 || (siguiente && !siguienteConTipo)) {
        var pareja = nuevaFila();
        if (pareja) {
          var selTipo = pareja.querySelector(".af-tipo");
          selTipo.value = fila.querySelector(".af-tipo").value;
          pareja.setAttribute("data-auto", "1");
          cargarEquipos(pareja, selTipo.value, null);
        }
      }
    } else {
      // Si la fila era "delantera" y dejó una pareja automática vacía, se quita.
      if (siguiente && siguiente.getAttribute("data-auto") === "1" && !siguiente.querySelector(".af-tipo").value) {
        siguiente.remove();
      }
    }
    reetiquetarPlacas();
    actualizarContador();
  }

  function enlazarFila(fila) {
    var tipo = fila.querySelector(".af-tipo");
    var quitar = fila.querySelector(".af-quitar");
    var buscar = fila.querySelector(".af-equipo-buscar");
    var lista = fila.querySelector(".af-equipo-list");

    tipo.addEventListener("change", function () {
      cargarEquipos(fila, this.value, null);
      manejarPlacas(fila);
    });

    if (buscar && lista) {
      buscar.addEventListener("input", function () {
        if (!fila._equipos) {
          if (tipo && tipo.value) cargarEquipos(fila, tipo.value, null);
          return;
        }
        pintarOpciones(fila, fila._equipos, this.value);
      });
      buscar.addEventListener("focus", function () {
        if (fila._equipos) pintarOpciones(fila, fila._equipos, this.value);
      });
      document.addEventListener("click", function (e) {
        if (!lista.contains(e.target) && e.target !== buscar) {
          lista.classList.remove("is-open");
        }
      });
    }

    if (quitar) {
      quitar.addEventListener("click", function () {
        var filas = obtenerFilas();
        if (filas.length <= 1) {
          tipo.value = "";
          cargarEquipos(fila, null);
          reetiquetarPlacas();
          return;
        }
        fila.parentNode.removeChild(fila);
        reetiquetarPlacas();
        actualizarContador();
      });
    }

    // Filas re-renderizadas tras error de validación (vienen con data-tipo).
    var dataTipo = fila.getAttribute("data-tipo");
    if (dataTipo) {
      fila.removeAttribute("data-tipo");
      tipo.value = dataTipo;
      var oculto = fila.querySelector(".af-equipo-hidden");
      cargarEquipos(fila, dataTipo, oculto ? oculto.value : null);
      manejarPlacas(fila);
    }
  }

  function inicializar() {
    obtenerFilas().forEach(enlazarFila);

    if (btnAgregar) {
      btnAgregar.addEventListener("click", function () {
        nuevaFila();
      });
    }

    if (formulario) {
      formulario.addEventListener("submit", function (e) {
        var error = null;
        var conEquipo = 0;
        obtenerFilas().forEach(function (fila, idx) {
          var tipo = fila.querySelector(".af-tipo");
          var equipo = fila.querySelector(".af-equipo-hidden");

          if (!tipo.value && (!equipo || !equipo.value)) {
            // Fila vacía: se omite del envío.
            fila.querySelectorAll("select, input").forEach(function (el) {
              el.disabled = true;
            });
            return;
          }

          conEquipo++;
          if (tipo.value && (!equipo || !equipo.value) && !error) {
            error = "Fila " + (idx + 1) + ": seleccione el N° de Serie / Lote del equipo.";
          }
        });

        if (error) {
          e.preventDefault();
          alert(error);
          return;
        }
        if (conEquipo === 0) {
          e.preventDefault();
          alert("Agregue al menos un equipo a afectar.");
        }
      });
    }

    actualizarContador();
    reetiquetarPlacas();
  }

  inicializar();
});