/**
 * Filtrado dinámico Tipo de Equipo -> N° de Serie / Lote, en el formulario
 * de Afectacion del Django Admin (apps/afectaciones/admin.py).
 *
 * Al cambiar el select "tipo_equipamiento", consulta el endpoint
 * /admin/afectaciones/afectacion/equipamiento-por-tipo/<tipo_id>/
 * y repuebla el select "equipamiento" con las opciones filtradas.
 */
document.addEventListener("DOMContentLoaded", function () {
    const selectTipo = document.getElementById("id_tipo_equipamiento");
    const selectEquipamiento = document.getElementById("id_equipamiento");

    if (!selectTipo || !selectEquipamiento) {
        return;
    }

    function limpiarSelectEquipamiento(mensaje) {
        selectEquipamiento.innerHTML = "";
        const opcionVacia = document.createElement("option");
        opcionVacia.value = "";
        opcionVacia.textContent = mensaje;
        selectEquipamiento.appendChild(opcionVacia);
    }

    function cargarEquipamientoPorTipo(tipoId, idPreseleccionado) {
        if (!tipoId) {
            limpiarSelectEquipamiento("--- Seleccione un tipo primero ---");
            return;
        }

        limpiarSelectEquipamiento("Cargando...");

        const url = `/admin/afectaciones/afectacion/equipamiento-por-tipo/${tipoId}/`;

        fetch(url, { headers: { "X-Requested-With": "XMLHttpRequest" } })
            .then((respuesta) => respuesta.json())
            .then((data) => {
                selectEquipamiento.innerHTML = "";

                if (!data.resultados || data.resultados.length === 0) {
                    const opcion = document.createElement("option");
                    opcion.value = "";
                    opcion.textContent = "No hay equipamiento disponible de este tipo";
                    selectEquipamiento.appendChild(opcion);
                    return;
                }

                const opcionInicial = document.createElement("option");
                opcionInicial.value = "";
                opcionInicial.textContent = "--- Seleccione el N° de Serie / Lote ---";
                selectEquipamiento.appendChild(opcionInicial);

                data.resultados.forEach((item) => {
                    const opcion = document.createElement("option");
                    opcion.value = item.id;
                    opcion.textContent = item.texto;
                    if (idPreseleccionado && String(item.id) === String(idPreseleccionado)) {
                        opcion.selected = true;
                    }
                    selectEquipamiento.appendChild(opcion);
                });
            })
            .catch(() => {
                limpiarSelectEquipamiento("Error al cargar. Intente de nuevo.");
            });
    }

    // Al cambiar el tipo, recarga el segundo select (sin preselección).
    selectTipo.addEventListener("change", function () {
        cargarEquipamientoPorTipo(this.value, null);
    });

    // Si estamos EDITANDO una afectación existente, el backend ya dejó
    // el tipo precargado (ver forms.py __init__); disparamos la carga
    // inicial para refrescar las opciones y mantener la selección actual.
    if (selectTipo.value) {
        const idActual = selectEquipamiento.value;
        cargarEquipamientoPorTipo(selectTipo.value, idActual);
    }
});