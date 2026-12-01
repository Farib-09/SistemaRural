import re

import tkinter as tk
from datetime import datetime, timedelta
from tkinter import ttk, messagebox
from typing import Optional

# ---------------- CONSTANTES ----------------
FORMATO_FECHA = "%Y-%m-%d"
FORMATO_HORA = "%H:%M"
HORA_APERTURA = 8          # primera cita: 08:00
HORA_CIERRE = 18           # la última cita empieza antes de las 18:00
BLOQUE_MINUTOS = 30        # las citas van en bloques de 30 minutos
MAX_DIAS_ANTICIPACION = 365

PATRON_NOMBRE = r"[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]+"
PATRON_MEDICAMENTO = r"[A-Za-z0-9ÁÉÍÓÚáéíóúÑñÜü .-]+"

# Secciones médicas disponibles (se pueden agregar más a la lista)
ESPECIALIDADES = [
    "Medicina General",
    "Obstetricia",
    "Dermatología",
    "Pediatría",
    "Odontología",
    "Cardiología",
]

MAX_STOCK = 9999           # máximo de unidades por medicamento
STOCK_BAJO = 5             # con este número o menos, la fila sale en rojo

COLOR_VERDE = "#4CAF50"
COLOR_AZUL = "#5DADE2"
COLOR_ROJO = "#E57373"

# ---------------- EXCEPCIONES PERSONALIZADAS ----------------
class PacienteDuplicadoError(Exception):
    """Ya existe un paciente registrado con ese DNI."""

class HorarioOcupadoError(Exception):
    """Ya hay una cita agendada en esa fecha y hora."""

class MedicamentoDuplicadoError(Exception):
    """Ya existe un medicamento con ese nombre en el inventario."""

class StockInsuficienteError(Exception):
    """No hay suficientes unidades del medicamento."""

# ---------------- VALIDACIONES (funciones puras) ----------------
def normalizar_espacios(texto):
    """'  Juan    Pérez ' -> 'Juan Pérez'."""
    return " ".join(texto.split())

def validar_nombre(nombre):
    nombre = normalizar_espacios(nombre)
    if not nombre:
        raise ValueError("El nombre es obligatorio.")
    if not (3 <= len(nombre) <= 50):
        raise ValueError("El nombre debe tener entre 3 y 50 caracteres.")
    if not re.fullmatch(PATRON_NOMBRE, nombre):
        raise ValueError("El nombre solo debe contener letras y espacios.")
    return nombre.title()

def validar_dni(dni):
    dni = dni.strip()
    if not dni:
        raise ValueError("El DNI es obligatorio.")
    if not re.fullmatch(r"[0-9]{8}", dni):
        raise ValueError("El DNI debe tener exactamente 8 dígitos (solo números).")
    return dni

def validar_telefono(telefono):
    telefono = telefono.strip()
    if not telefono:
        raise ValueError("El teléfono es obligatorio.")
    if not re.fullmatch(r"9[0-9]{8}", telefono):
        raise ValueError("El teléfono debe tener 9 dígitos y empezar con 9.")
    return telefono

def validar_paciente(nombre, dni, telefono):
    """Valida todos los campos y devuelve (nombre, dni, telefono) normalizados."""
    return validar_nombre(nombre), validar_dni(dni), validar_telefono(telefono)

def validar_fecha_hora(fecha, hora, ahora=None):
    """Devuelve un datetime válido para una cita."""
    ahora = ahora or datetime.now()

    if not fecha.strip() or not hora.strip():
        raise ValueError("La fecha y la hora son obligatorias.")

    try:
        dia = datetime.strptime(fecha.strip(), FORMATO_FECHA)
    except ValueError:
        raise ValueError(
            "La fecha debe tener el formato AAAA-MM-DD y ser válida.") from None

    try:
        momento = datetime.strptime(hora.strip(), FORMATO_HORA)
    except ValueError:
        raise ValueError(
            "La hora debe tener el formato HH:MM (00:00 a 23:59).") from None

    inicio = dia.replace(hour=momento.hour, minute=momento.minute)

    if inicio < ahora:
        raise ValueError("No se puede agendar una cita en el pasado.")
    if inicio > ahora + timedelta(days=MAX_DIAS_ANTICIPACION):
        raise ValueError(
            f"Solo se agenda con hasta {MAX_DIAS_ANTICIPACION} días de anticipación.")
    if not (HORA_APERTURA <= inicio.hour < HORA_CIERRE):
        raise ValueError(
            f"El horario de atención es de {HORA_APERTURA:02d}:00 "
            f"a {HORA_CIERRE:02d}:00.")
    if inicio.minute % BLOQUE_MINUTOS != 0:
        raise ValueError(
            f"Las citas se agendan en bloques de {BLOQUE_MINUTOS} minutos "
            "(por ejemplo 09:00 o 09:30).")
    return inicio

def validar_especialidad(especialidad):
    if not especialidad:
        raise ValueError("Seleccione una especialidad.")
    if especialidad not in ESPECIALIDADES:
        raise ValueError("La especialidad seleccionada no es válida.")
    return especialidad

def validar_medicamento(nombre):
    nombre = normalizar_espacios(nombre)
    if not nombre:
        raise ValueError("El nombre del medicamento es obligatorio.")
    if not (3 <= len(nombre) <= 40):
        raise ValueError("El medicamento debe tener entre 3 y 40 caracteres.")
    if not re.fullmatch(PATRON_MEDICAMENTO, nombre):
        raise ValueError("El medicamento solo puede tener letras, números, "
                         "espacios, punto y guion.")
    return nombre[0].upper() + nombre[1:]

def validar_cantidad(texto, minimo=0):
    """Convierte el texto a entero y verifica el rango permitido."""
    texto = str(texto).strip()
    if not texto:
        raise ValueError("La cantidad es obligatoria.")
    if not texto.isdigit():
        raise ValueError("La cantidad debe ser un número entero.")
    cantidad = int(texto)
    if not (minimo <= cantidad <= MAX_STOCK):
        raise ValueError(f"La cantidad debe estar entre {minimo} y {MAX_STOCK}.")
    return cantidad

def validar_diagnostico(diagnostico):
    diagnostico = normalizar_espacios(diagnostico)
    if not diagnostico:
        raise ValueError("El diagnóstico es obligatorio.")
    if len(diagnostico) < 3:
        raise ValueError("El diagnóstico es demasiado corto.")
    return diagnostico

# ---------------- CLASES ----------------
class Paciente:
    def __init__(self, nombre, dni, telefono):
        self._nombre = nombre
        self._dni = dni
        self._telefono = telefono

    @property
    def nombre(self):
        return self._nombre

    @property
    def dni(self):
        return self._dni

    @property
    def telefono(self):
        return self._telefono

    @property
    def etiqueta(self):
        return f"{self._nombre} - {self._dni}"

class Cita:
    """Cita de un paciente en una especialidad, en una fecha y hora."""
    def __init__(self, paciente, inicio, especialidad):
        self._paciente = paciente
        self._inicio = inicio
        self._especialidad = especialidad

    @property
    def paciente(self):
        return self._paciente

    @property
    def inicio(self):
        return self._inicio

    @property
    def especialidad(self):
        return self._especialidad

    @property
    def resumen(self):
        return (f"{self._paciente.nombre} | {self._especialidad} | "
                f"{self._inicio.strftime(FORMATO_FECHA)} | "
                f"{self._inicio.strftime(FORMATO_HORA)}")

class Medicamento:
    """Un medicamento del inventario; 'cantidad' indica cuántas unidades hay."""
    def __init__(self, nombre, cantidad):
        self._nombre = nombre
        self._cantidad = cantidad

    @property
    def nombre(self):
        return self._nombre

    @property
    def cantidad(self):
        return self._cantidad

    @cantidad.setter
    def cantidad(self, valor):
        if valor < 0:
            raise ValueError("La cantidad no puede ser negativa.")
        self._cantidad = valor

    @property
    def etiqueta(self):
        return f"{self._nombre} (stock: {self._cantidad})"

class Receta:
    def __init__(self, paciente, especialidad, diagnostico, items, fecha):
        self._paciente = paciente
        self._especialidad = especialidad
        self._diagnostico = diagnostico
        self._items = list(items)     # lista de (medicamento, cantidad, indicación)
        self._fecha = fecha

    @property
    def texto(self):
        """Devuelve la receta lista para mostrarse en pantalla."""
        linea = "=" * 46
        lineas = [
            linea,
            "          RURAL-PE | RECETA MÉDICA",
            linea,
            f"Fecha:         {self._fecha.strftime('%Y-%m-%d %H:%M')}",
            f"Paciente:      {self._paciente.nombre}",
            f"DNI:           {self._paciente.dni}",
            f"Especialidad:  {self._especialidad}",
            f"Diagnóstico:   {self._diagnostico}",
            "-" * 46,
            "Medicamentos:",
        ]
        for numero, (nombre, cantidad, indicacion) in enumerate(self._items, 1):
            lineas.append(f"  {numero}. {nombre} - {cantidad} unidad(es)")
            if indicacion:
                lineas.append(f"     Indicación: {indicacion}")
        lineas += ["", "", "        ____________________",
                   "          Firma del médico", linea]
        return "\n".join(lineas)

class Sistema:
    """Guarda y controla todos los datos: pacientes, citas, inventario y recetas."""
    def __init__(self):
        self._pacientes = []
        self._citas = []
        self._inventario = []
        self._recetas = []

    @property
    def pacientes(self):
        return tuple(self._pacientes)

    @property
    def citas(self):
        # Siempre ordenadas por fecha y hora.
        return tuple(sorted(self._citas, key=lambda c: c.inicio))

    @property
    def inventario(self):
        return tuple(self._inventario)

    @property
    def recetas(self):
        return tuple(self._recetas)

    # ---------- pacientes ----------
    def buscar_paciente_por_dni(self, dni) -> Optional[Paciente]:
        return next((p for p in self._pacientes if p.dni == dni), None)

    def guardar_paciente(self, nombre, dni, telefono):
        nombre, dni, telefono = validar_paciente(nombre, dni, telefono)

        if self.buscar_paciente_por_dni(dni) is not None:
            raise PacienteDuplicadoError("Ya existe un paciente con ese DNI.")

        paciente = Paciente(nombre, dni, telefono)
        self._pacientes.append(paciente)
        return paciente

    def eliminar_paciente(self, dni):
        """Elimina al paciente y también sus citas."""
        paciente = self.buscar_paciente_por_dni(dni)
        if paciente is None:
            raise ValueError("El paciente seleccionado no está registrado.")
        self._pacientes.remove(paciente)
        self._citas = [c for c in self._citas if c.paciente.dni != dni]
        return paciente

    # ---------- citas ----------
    def agendar_cita(self, dni, especialidad, fecha, hora, ahora=None):
        if not dni:
            raise ValueError("Seleccione un paciente.")

        paciente = self.buscar_paciente_por_dni(dni)
        if paciente is None:
            raise ValueError("El paciente seleccionado no está registrado.")

        especialidad = validar_especialidad(especialidad)
        inicio = validar_fecha_hora(fecha, hora, ahora)

        if any(c.inicio == inicio for c in self._citas):
            raise HorarioOcupadoError("Ese horario ya está ocupado.")

        cita = Cita(paciente, inicio, especialidad)
        self._citas.append(cita)
        return cita

    def eliminar_cita(self, inicio):
        for cita in self._citas:
            if cita.inicio == inicio:
                self._citas.remove(cita)
                return cita
        raise ValueError("La cita seleccionada no existe.")

    # ---------- inventario ----------
    def buscar_medicamento(self, nombre) -> Optional[Medicamento]:
        # La búsqueda ignora mayúsculas y espacios de más.
        clave = normalizar_espacios(nombre).lower()
        return next((m for m in self._inventario
                     if m.nombre.lower() == clave), None)

    def agregar_medicamento(self, nombre, cantidad):
        nombre = validar_medicamento(nombre)
        cantidad = validar_cantidad(cantidad)

        if self.buscar_medicamento(nombre) is not None:
            raise MedicamentoDuplicadoError(
                "Ese medicamento ya está en el inventario.")

        medicamento = Medicamento(nombre, cantidad)
        self._inventario.append(medicamento)
        return medicamento

    def modificar_cantidad(self, nombre, cantidad):
        medicamento = self.buscar_medicamento(nombre)
        if medicamento is None:
            raise ValueError("El medicamento seleccionado no existe.")
        medicamento.cantidad = validar_cantidad(cantidad)
        return medicamento

    def eliminar_medicamento(self, nombre):
        medicamento = self.buscar_medicamento(nombre)
        if medicamento is None:
            raise ValueError("El medicamento seleccionado no existe.")
        self._inventario.remove(medicamento)
        return medicamento

    # ---------- recetas ----------
    def generar_receta(self, cita, diagnostico, items):
        """Genera la receta de una cita y descuenta el stock recetado.
        La especialidad y el paciente se toman de la cita agendada.
        items: lista de (nombre_medicamento, cantidad, indicación)."""
        if cita is None:
            raise ValueError("Seleccione una cita.")
        if cita not in self._citas:
            raise ValueError("La cita seleccionada ya no existe.")

        diagnostico = validar_diagnostico(diagnostico)
        if not items:
            raise ValueError("Agregue al menos un medicamento a la receta.")

        # Primero se revisa todo el stock; solo si alcanza se descuenta.
        # Así nunca queda una receta a medias.
        revisados = []
        for nombre, cantidad, indicacion in items:
            medicamento = self.buscar_medicamento(nombre)
            if medicamento is None:
                raise ValueError(f"El medicamento {nombre} ya no existe.")
            if any(m is medicamento for m, _, _ in revisados):
                raise ValueError(f"{nombre} está repetido en la receta.")
            if cantidad > medicamento.cantidad:
                raise StockInsuficienteError(
                    f"Stock insuficiente de {medicamento.nombre}: "
                    f"hay {medicamento.cantidad} y se piden {cantidad}.")
            revisados.append((medicamento, cantidad, indicacion))

        for medicamento, cantidad, _ in revisados:
            medicamento.cantidad = medicamento.cantidad - cantidad

        receta = Receta(cita.paciente, cita.especialidad, diagnostico,
                        [(m.nombre, c, i) for m, c, i in revisados],
                        datetime.now())
        self._recetas.append(receta)
        return receta

# ---------------- INTERFAZ GRÁFICA ----------------
class AppCitas:

    # ---------- funcionamiento del GUI: actualización de datos y acciones ----------
    def _refrescar_pacientes(self):
        self.tabla_pacientes.delete(*self.tabla_pacientes.get_children())
        for p in self.sistema.pacientes:
            # El DNI se usa como identificador de la fila.
            self.tabla_pacientes.insert("", tk.END, iid=p.dni,
                                        values=(p.dni, p.nombre, p.telefono))
        self.combo_paciente["values"] = [p.etiqueta
                                         for p in self.sistema.pacientes]
        self.combo_paciente.set("")
    def _refrescar_citas(self):
        self.tabla_citas.delete(*self.tabla_citas.get_children())
        for c in self.sistema.citas:
            # La fecha y hora (única por cita) se usa como identificador.
            self.tabla_citas.insert(
                "", tk.END, iid=c.inicio.strftime("%Y%m%d%H%M"),
                values=(c.paciente.nombre, c.especialidad,
                        c.inicio.strftime(FORMATO_FECHA),
                        c.inicio.strftime(FORMATO_HORA)))
        # El combo de la pestaña Receta debe reflejar siempre las citas actuales.
        self.combo_cita_receta["values"] = [c.resumen
                                            for c in self.sistema.citas]
        self.combo_cita_receta.set("")
        self.var_esp_receta.set("")
    def _refrescar_inventario(self):
        self.tabla_inventario.delete(*self.tabla_inventario.get_children())
        for m in self.sistema.inventario:
            etiqueta = ("bajo",) if m.cantidad <= STOCK_BAJO else ()
            self.tabla_inventario.insert("", tk.END, iid=m.nombre,
                                         values=(m.nombre, m.cantidad),
                                         tags=etiqueta)
        # El combo de la receta muestra el stock actualizado.
        self.combo_med_receta["values"] = [m.etiqueta
                                           for m in self.sistema.inventario]
        self.combo_med_receta.set("")
    def _refrescar_items_receta(self):
        self.tabla_items.delete(*self.tabla_items.get_children())
        for nombre, cantidad, indicacion in self.items_receta:
            self.tabla_items.insert("", tk.END, iid=nombre,
                                    values=(nombre, cantidad, indicacion))
    def registrar_paciente(self):
        try:
            paciente = self.sistema.guardar_paciente(
                self.entry_nombre.get(), self.entry_dni.get(),
                self.entry_tel.get())
        except PacienteDuplicadoError as error:
            messagebox.showwarning("Paciente duplicado", str(error))
        except ValueError as error:
            messagebox.showerror("Datos no válidos", str(error))
        else:
            self._refrescar_pacientes()
            self.limpiar_paciente()
            self.estado.set(f"Lista: paciente {paciente.nombre} registrado. "
                            f"Total: {len(self.sistema.pacientes)}.")
    def limpiar_paciente(self):
        for entry in (self.entry_nombre, self.entry_dni, self.entry_tel):
            entry.delete(0, tk.END)
    def eliminar_paciente(self):
        seleccion = self.tabla_pacientes.selection()
        if not seleccion:
            messagebox.showwarning("Eliminar",
                                   "Seleccione un paciente de la tabla.")
            return
        dni = seleccion[0]
        if not messagebox.askyesno(
                "Confirmar",
                "Se eliminará el paciente y todas sus citas. ¿Continuar?"):
            return
        try:
            paciente = self.sistema.eliminar_paciente(dni)
        except ValueError as error:
            messagebox.showerror("Error", str(error))
        else:
            self._refrescar_pacientes()
            self._refrescar_citas()      # sus citas también desaparecieron
            self.estado.set(f"Lista: paciente {paciente.nombre} eliminado.")
    def agendar(self):
        indice = self.combo_paciente.current()   # -1 si no hay selección
        dni = self.sistema.pacientes[indice].dni if indice >= 0 else ""
        try:
            cita = self.sistema.agendar_cita(
                dni, self.combo_esp_cita.get(),
                self.entry_fecha.get(), self.entry_hora.get())
        except HorarioOcupadoError as error:
            messagebox.showwarning("Horario ocupado", str(error))
        except ValueError as error:
            messagebox.showerror("Datos no válidos", str(error))
        else:
            self._refrescar_citas()
            self.entry_fecha.delete(0, tk.END)
            self.entry_hora.delete(0, tk.END)
            self.combo_paciente.set("")
            self.combo_esp_cita.set("")
            self.estado.set(f"Lista: cita agendada ({cita.resumen}).")
    def eliminar_cita(self):
        seleccion = self.tabla_citas.selection()
        if not seleccion:
            messagebox.showwarning("Eliminar", "Seleccione una cita de la tabla.")
            return
        inicio = datetime.strptime(seleccion[0], "%Y%m%d%H%M")
        try:
            self.sistema.eliminar_cita(inicio)
        except ValueError as error:
            messagebox.showerror("Error", str(error))
        else:
            self._refrescar_citas()
            self.estado.set("Lista: cita eliminada.")
    def _cargar_medicamento(self, _evento=None):
        """Al seleccionar una fila, copia sus datos a los campos para editarlos."""
        seleccion = self.tabla_inventario.selection()
        if not seleccion:
            return
        medicamento = self.sistema.buscar_medicamento(seleccion[0])
        if medicamento is None:
            return
        self.entry_med_nombre.delete(0, tk.END)
        self.entry_med_nombre.insert(0, medicamento.nombre)
        self.entry_med_cantidad.delete(0, tk.END)
        self.entry_med_cantidad.insert(0, str(medicamento.cantidad))
    def _limpiar_medicamento(self):
        self.entry_med_nombre.delete(0, tk.END)
        self.entry_med_cantidad.delete(0, tk.END)
    def agregar_medicamento(self):
        try:
            med = self.sistema.agregar_medicamento(
                self.entry_med_nombre.get(), self.entry_med_cantidad.get())
        except MedicamentoDuplicadoError as error:
            messagebox.showwarning("Medicamento duplicado", str(error))
        except ValueError as error:
            messagebox.showerror("Datos no válidos", str(error))
        else:
            self._refrescar_inventario()
            self._limpiar_medicamento()
            self.estado.set(f"Lista: {med.nombre} agregado "
                            f"({med.cantidad} unidades).")
    def modificar_medicamento(self):
        seleccion = self.tabla_inventario.selection()
        if not seleccion:
            messagebox.showwarning("Modificar",
                                   "Seleccione un medicamento de la tabla.")
            return
        try:
            med = self.sistema.modificar_cantidad(
                seleccion[0], self.entry_med_cantidad.get())
        except ValueError as error:
            messagebox.showerror("Datos no válidos", str(error))
        else:
            self._refrescar_inventario()
            self._limpiar_medicamento()
            self.estado.set(f"Lista: {med.nombre} ahora tiene "
                            f"{med.cantidad} unidades.")
    def eliminar_medicamento(self):
        seleccion = self.tabla_inventario.selection()
        if not seleccion:
            messagebox.showwarning("Eliminar",
                                   "Seleccione un medicamento de la tabla.")
            return
        if not messagebox.askyesno("Confirmar",
                                   "¿Eliminar el medicamento del inventario?"):
            return
        try:
            med = self.sistema.eliminar_medicamento(seleccion[0])
        except ValueError as error:
            messagebox.showerror("Error", str(error))
        else:
            self._refrescar_inventario()
            self._limpiar_medicamento()
            self.estado.set(f"Lista: {med.nombre} eliminado del inventario.")
    def _cita_seleccionada(self):
        """Devuelve la cita elegida en el combo de la receta (o None)."""
        indice = self.combo_cita_receta.current()
        return self.sistema.citas[indice] if indice >= 0 else None
    def _mostrar_especialidad(self, _evento=None):
        """Al elegir una cita, escribe automáticamente su especialidad."""
        cita = self._cita_seleccionada()
        self.var_esp_receta.set(cita.especialidad if cita else "")
    def anadir_item_receta(self):
        indice = self.combo_med_receta.current()
        if indice < 0:
            messagebox.showwarning("Receta", "Seleccione un medicamento.")
            return
        medicamento = self.sistema.inventario[indice]
        try:
            cantidad = validar_cantidad(self.entry_cant_receta.get(), minimo=1)
        except ValueError as error:
            messagebox.showerror("Datos no válidos", str(error))
            return
        if cantidad > medicamento.cantidad:
            messagebox.showwarning(
                "Stock insuficiente",
                f"Solo hay {medicamento.cantidad} unidades de "
                f"{medicamento.nombre}.")
            return
        if any(item[0] == medicamento.nombre for item in self.items_receta):
            messagebox.showwarning("Receta",
                                   "Ese medicamento ya está en la receta.")
            return
        indicacion = normalizar_espacios(self.entry_indicacion.get())
        self.items_receta.append((medicamento.nombre, cantidad, indicacion))
        self._refrescar_items_receta()
        self.combo_med_receta.set("")
        self.entry_cant_receta.delete(0, tk.END)
        self.entry_indicacion.delete(0, tk.END)
    def quitar_item_receta(self):
        seleccion = self.tabla_items.selection()
        if not seleccion:
            messagebox.showwarning("Receta",
                                   "Seleccione un medicamento de la tabla.")
            return
        self.items_receta = [i for i in self.items_receta
                             if i[0] != seleccion[0]]
        self._refrescar_items_receta()
    def generar_receta(self):
        try:
            receta = self.sistema.generar_receta(
                self._cita_seleccionada(), self.entry_diagnostico.get(),
                self.items_receta)
        except StockInsuficienteError as error:
            messagebox.showwarning("Stock insuficiente", str(error))
        except ValueError as error:
            messagebox.showerror("Datos no válidos", str(error))
        else:
            # Se muestra la receta en el cuadro de texto (solo lectura).
            self.texto_receta.configure(state="normal")
            self.texto_receta.delete("1.0", tk.END)
            self.texto_receta.insert("1.0", receta.texto)
            self.texto_receta.configure(state="disabled")

            # Se limpia el formulario y se actualiza el stock descontado.
            self.items_receta = []
            self._refrescar_items_receta()
            self._refrescar_inventario()
            self.combo_cita_receta.set("")
            self.var_esp_receta.set("")
            self.entry_diagnostico.delete(0, tk.END)
            self.estado.set("Lista: receta generada y stock actualizado.")
    # ---------- construcción de la interfaz gráfica ----------
    def _limitar(self, patron, maximo):
        """Restringe lo que se puede escribir (evita errores antes de validar)."""
        def permitir(texto_propuesto):
            return (len(texto_propuesto) <= maximo
                    and re.fullmatch(patron, texto_propuesto) is not None)
        return (self.ventana.register(permitir), "%P")
    def _campo(self, padre, fila, etiqueta, patron=None, maximo=None):
        ttk.Label(padre, text=etiqueta).grid(
            row=fila, column=0, sticky="w", padx=(6, 10), pady=3)
        opciones = {}
        if patron is not None:
            opciones = {"validate": "key",
                        "validatecommand": self._limitar(patron, maximo)}
        entry = ttk.Entry(padre, width=34, **opciones)
        entry.grid(row=fila, column=1, sticky="ew", padx=(0, 6), pady=3)
        return entry
    def _combo(self, padre, fila, etiqueta, valores=()):
        ttk.Label(padre, text=etiqueta).grid(
            row=fila, column=0, sticky="w", padx=(6, 10), pady=3)
        combo = ttk.Combobox(padre, state="readonly", width=31,
                             values=list(valores))
        combo.grid(row=fila, column=1, sticky="ew", padx=(0, 6), pady=3)
        return combo
    def _boton(self, padre, texto, color, comando):
        return tk.Button(padre, text=texto, bg=color, fg="white",
                         activebackground=color, activeforeground="white",
                         relief="flat", bd=0, padx=12, pady=4,
                         cursor="hand2", command=comando)
    def _crear_tabla(self, padre, columnas, alto=5):
        """columnas: lista de (id, encabezado, ancho)."""
        contenedor = ttk.Frame(padre)
        contenedor.pack(fill="x", pady=(8, 0))
        tabla = ttk.Treeview(contenedor, columns=[c[0] for c in columnas],
                             show="headings", height=alto,
                             selectmode="browse")
        for id_col, encabezado, ancho in columnas:
            tabla.heading(id_col, text=encabezado)
            tabla.column(id_col, width=ancho, anchor="center")
        barra = ttk.Scrollbar(contenedor, orient="vertical",
                              command=tabla.yview)
        tabla.configure(yscrollcommand=barra.set)
        tabla.pack(side="left", fill="x", expand=True)
        barra.pack(side="right", fill="y")
        return tabla
    def _crear_seccion_paciente(self):
        grupo = ttk.LabelFrame(self.marco_pacientes, text="Datos del paciente",
                               padding=6)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        self.entry_nombre = self._campo(
            grupo, 0, "Nombre completo:", r"[A-Za-zÁÉÍÓÚáéíóúÑñÜü ]*", 50)
        self.entry_dni = self._campo(grupo, 1, "DNI (8 dígitos):",
                                     r"[0-9]*", 8)
        self.entry_tel = self._campo(grupo, 2, "Teléfono (empieza con 9):",
                                     r"9?[0-9]*", 9)

        botones = ttk.Frame(self.marco_pacientes)
        botones.pack(fill="x", pady=(8, 0))
        self._boton(botones, "Registrar", COLOR_VERDE,
                    self.registrar_paciente).pack(side="left", padx=(0, 6))
        self._boton(botones, "Limpiar", COLOR_AZUL,
                    self.limpiar_paciente).pack(side="left", padx=(0, 6))
        self._boton(botones, "Eliminar seleccionado", COLOR_ROJO,
                    self.eliminar_paciente).pack(side="left")

        self.tabla_pacientes = self._crear_tabla(self.marco_pacientes, [
            ("dni", "DNI", 90),
            ("nombre", "Nombre completo", 190),
            ("telefono", "Teléfono", 90),
        ], alto=8)
    def _crear_seccion_cita(self):
        grupo = ttk.LabelFrame(self.marco_citas, text="Agendar cita", padding=6)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        self.combo_paciente = self._combo(grupo, 0, "Paciente:")
        self.combo_esp_cita = self._combo(grupo, 1, "Especialidad:",
                                          ESPECIALIDADES)
        self.entry_fecha = self._campo(grupo, 2, "Fecha (AAAA-MM-DD):",
                                       r"[0-9-]*", 10)
        self.entry_hora = self._campo(grupo, 3, "Hora (HH:MM):",
                                      r"[0-9:]*", 5)

        botones = ttk.Frame(self.marco_citas)
        botones.pack(fill="x", pady=(8, 0))
        self._boton(botones, "Agendar cita", COLOR_VERDE,
                    self.agendar).pack(side="left", padx=(0, 6))
        self._boton(botones, "Eliminar seleccionada", COLOR_ROJO,
                    self.eliminar_cita).pack(side="left")

        self.tabla_citas = self._crear_tabla(self.marco_citas, [
            ("paciente", "Paciente", 170),
            ("especialidad", "Especialidad", 120),
            ("fecha", "Fecha", 80),
            ("hora", "Hora", 60),
        ], alto=8)
    def _crear_seccion_inventario(self):
        grupo = ttk.LabelFrame(self.marco_inventario, text="Medicamento",
                               padding=6)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        self.entry_med_nombre = self._campo(
            grupo, 0, "Nombre:", r"[A-Za-z0-9ÁÉÍÓÚáéíóúÑñÜü .-]*", 40)
        self.entry_med_cantidad = self._campo(
            grupo, 1, "Cantidad (unidades):", r"[0-9]*", 4)

        botones = ttk.Frame(self.marco_inventario)
        botones.pack(fill="x", pady=(8, 0))
        self._boton(botones, "Agregar", COLOR_VERDE,
                    self.agregar_medicamento).pack(side="left", padx=(0, 6))
        self._boton(botones, "Modificar cantidad", COLOR_AZUL,
                    self.modificar_medicamento).pack(side="left", padx=(0, 6))
        self._boton(botones, "Eliminar seleccionado", COLOR_ROJO,
                    self.eliminar_medicamento).pack(side="left")

        ttk.Label(self.marco_inventario,
                  text="Seleccione una fila para editar su cantidad. "
                       f"En rojo: {STOCK_BAJO} unidades o menos."
                  ).pack(anchor="w", pady=(8, 0))

        self.tabla_inventario = self._crear_tabla(self.marco_inventario, [
            ("nombre", "Medicamento", 240),
            ("cantidad", "Cantidad", 100),
        ], alto=10)
        self.tabla_inventario.tag_configure("bajo", foreground="red")
        self.tabla_inventario.bind("<<TreeviewSelect>>",
                                   self._cargar_medicamento)
    def _crear_seccion_receta(self):
        grupo = ttk.LabelFrame(self.marco_receta, text="Datos de la receta",
                               padding=6)
        grupo.pack(fill="x")
        grupo.columnconfigure(1, weight=1)

        # La receta se genera a partir de una cita ya agendada.
        self.combo_cita_receta = self._combo(grupo, 0, "Cita agendada:")
        self.combo_cita_receta.bind("<<ComboboxSelected>>",
                                    self._mostrar_especialidad)

        # La especialidad no se escribe: se copia de la cita elegida.
        self.var_esp_receta = tk.StringVar()
        self.entry_esp_receta = self._campo(grupo, 1, "Especialidad:")
        self.entry_esp_receta.configure(textvariable=self.var_esp_receta,
                                        state="readonly")

        self.entry_diagnostico = self._campo(grupo, 2, "Diagnóstico:",
                                             r".*", 80)

        grupo_med = ttk.LabelFrame(self.marco_receta, text="Medicamentos",
                                   padding=6)
        grupo_med.pack(fill="x", pady=(8, 0))
        grupo_med.columnconfigure(1, weight=1)

        self.combo_med_receta = self._combo(grupo_med, 0, "Medicamento:")
        self.entry_cant_receta = self._campo(grupo_med, 1, "Cantidad:",
                                             r"[0-9]*", 4)
        self.entry_indicacion = self._campo(grupo_med, 2, "Indicación:",
                                            r".*", 60)

        botones = ttk.Frame(self.marco_receta)
        botones.pack(fill="x", pady=(8, 0))
        self._boton(botones, "Añadir a la receta", COLOR_AZUL,
                    self.anadir_item_receta).pack(side="left", padx=(0, 6))
        self._boton(botones, "Quitar seleccionado", COLOR_ROJO,
                    self.quitar_item_receta).pack(side="left", padx=(0, 6))
        self._boton(botones, "Generar receta", COLOR_VERDE,
                    self.generar_receta).pack(side="left")

        self.tabla_items = self._crear_tabla(self.marco_receta, [
            ("nombre", "Medicamento", 170),
            ("cantidad", "Cant.", 50),
            ("indicacion", "Indicación", 200),
        ], alto=3)

        self.texto_receta = tk.Text(self.marco_receta, height=12, width=56,
                                    font=("Courier New", 9), state="disabled")
        self.texto_receta.pack(pady=(8, 0))
    # ---------- inicialización y conexión de la interfaz ----------
    def __init__(self, ventana, sistema):
        self.ventana = ventana
        self.sistema = sistema
        self.items_receta = []    # medicamentos de la receta que se está armando
        ventana.title("RURAL-PE | Registro de pacientes")
        ventana.resizable(False, False)

        ttk.Style().configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

        ttk.Label(ventana, text="RURAL-PE | Registro de pacientes",
                  font=("Segoe UI", 14, "bold")).pack(anchor="w", padx=12,
                                                      pady=(12, 0))
        ttk.Label(ventana,
                  text="Ejemplo educativo: utiliza únicamente datos ficticios."
                  ).pack(anchor="w", padx=12, pady=(0, 8))

        # Cuatro pestañas; cada una es un marco independiente.
        self.pestanas = ttk.Notebook(ventana)
        self.pestanas.pack(fill="both", expand=True, padx=12)

        self.marco_pacientes = ttk.Frame(self.pestanas, padding=12)
        self.marco_citas = ttk.Frame(self.pestanas, padding=12)
        self.marco_inventario = ttk.Frame(self.pestanas, padding=12)
        self.marco_receta = ttk.Frame(self.pestanas, padding=12)
        self.pestanas.add(self.marco_pacientes, text="Pacientes")
        self.pestanas.add(self.marco_citas, text="Citas")
        self.pestanas.add(self.marco_inventario, text="Inventario")
        self.pestanas.add(self.marco_receta, text="Receta médica")

        self._crear_seccion_paciente()
        self._crear_seccion_cita()
        self._crear_seccion_inventario()
        self._crear_seccion_receta()

        self.estado = tk.StringVar(value="Lista: Registre un paciente ficticio.")
        ttk.Label(ventana, textvariable=self.estado, relief="sunken",
                  anchor="w", padding=(4, 2)).pack(fill="x", padx=12,
                                                   pady=(8, 12))

        self._refrescar_inventario()

if __name__ == "__main__":
    sistema = Sistema()
    # Medicamentos ficticios de ejemplo para probar el inventario.
    sistema.agregar_medicamento("Paracetamol 500mg", 50)
    sistema.agregar_medicamento("Ibuprofeno 400mg", 30)
    sistema.agregar_medicamento("Amoxicilina 500mg", 4)

    ventana = tk.Tk()
    AppCitas(ventana, sistema)
    ventana.mainloop()