# ============================================================
# TABLA PARAMÉTRICA — Q_ref de 1 kW a 10 kW (paso 1 kW)
# Script separado — importa funciones de Retrofit_CALCULOS
# ============================================================
# Coloca este archivo en la misma carpeta que Retrofit_CALCULOS.py
# Ejecutar: python tabla_parametrica_Qref.py
# ============================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from Retrofit_calculos import (calcular_retrofit,seleccionar_tuberia,geometria_evaporador,flujo_de_calor,)

# ============================================================
# PARÁMETROS FIJOS (iguales para todos los Q_ref)
# ============================================================

REFRIGERANTE  = "R22"       # fluorado original: "R22", "R134a", "R404A", "R507A"
T_evap        = -20.0         # temperatura de evaporación          [°C]
x_in          =  0.20         # calidad entrada al evaporador        [-]
x_out         =  1.00         # calidad salida                       [-]

T_air_in      = -10.0         # temperatura aire entrada             [°C]
T_air_out     = -15.0         # temperatura aire salida              [°C]
u_max         =   2.5         # velocidad máxima en contracción      [m/s]

tuberia       = "5/8"         # "1/4, 3/8", "1/2" o "5/8"
th            = 0.0001        # espesor de aleta                     [m]
Fp            = 0.0025        # paso de aleta (fin pitch)            [m]
St            = None          # paso transversal — None → 2 × D_ext
Sl            = None          # paso longitudinal — None → igual que St
orientacion   = "horizontal"

# Dimensionamiento automático
auto_dim      = True
L_FIJA        = 1.2           # longitud de tubo FIJA para todos los Q_ref [m]
                               # (N_T y N_f se ajustan para cubrir el área)
N_T_max       = 6
N_f_max       = 6
margen_dim    = 0.10          # 10 % de sobredimensionamiento

# Geometría de referencia (para calcular q_flux inicial)
N_T_ref       = 6
N_f_ref       = 6
L_o_ref       = L_FIJA        # coherente con la longitud fija del dimensionamiento

# ============================================================
# BUCLE PARAMÉTRICO
# ============================================================

D_ext_ref, _, _ = seleccionar_tuberia(tuberia)
_, Area_ext_ref, _, _, _ = geometria_evaporador(
    N_T_ref, N_f_ref, L_o_ref, D_ext_ref, th=th, Fp=Fp
)

Q_range = range(1000, 11000, 1000)   # 1 kW … 10 kW

filas_orig = []
filas_r290 = []

print("\n  Calculando tabla paramétrica…")

for Q_ref in Q_range:
    q_flux = flujo_de_calor(Area_ext_ref, Q_ref)

    kwargs = dict(
        T_evap=T_evap, x_in=x_in, x_out=x_out,
        Q_ref=Q_ref, q_flux=q_flux,
        T_air_in=T_air_in, T_air_out=T_air_out, u_max=u_max,
        tuberia=tuberia,
        N_T=N_T_ref, N_f=N_f_ref, L_o=L_o_ref,
        th=th, Fp=Fp, St=St, Sl=Sl,
        orientacion=orientacion,
        auto_dim=auto_dim, L_fija=L_FIJA,
        N_T_max=N_T_max, N_f_max=N_f_max, margen_dim=margen_dim,
        verbose=False,
    )

    res_f = calcular_retrofit(REFRIGERANTE=REFRIGERANTE,  **kwargs)
    res_r = calcular_retrofit(REFRIGERANTE="R290",        **kwargs)

    def fila(res, Q_ref):
        return {
            "Q_ref [kW]":     Q_ref / 1000,
            "m_dot [g/s]":    round(res["m_dot"] * 1000,  3),
            "h_tp [W/m²K]":   round(res["h_tp"],          1),
            "h_ext [W/m²K]":  round(res["h_ext"],         1),
            "U [W/m²K]":      round(res["U_global"],      2),
            "dP_fric [Pa]":   round(res["dP_fric"],       1),
            "dP_acel [Pa]":   round(res["dP_acel"],       1),
            "dP_total [Pa]":  round(res["dP_total"],      1),
            "m_ref [g]":      round(res["m_ref_g"],       2),
            "A_lmdt [m²]":    round(res["A_lmdt"],        4),
            "Area_ext [m²]":  round(res["Area_ext"],      4),
            "Margen [%]":     round(res["margen_area"],   2),
            "N_T_dim":        res["N_T_dim"],
            "N_f_dim":        res["N_f_dim"],
            "L_o_dim [m]":    round(res["L_o_dim"],       3),
        }

    filas_orig.append(fila(res_f, Q_ref))
    filas_r290.append(fila(res_r, Q_ref))

# ============================================================
# IMPRESIÓN EN CONSOLA
# ============================================================

COL_W = 14   # ancho de columna

def imprimir_tabla(filas, titulo):
    if not filas:
        return
    sep  = "=" * (COL_W * len(filas[0]))
    sep2 = "-" * (COL_W * len(filas[0]))
    cols = list(filas[0].keys())

    print(f"\n{sep}")
    print(f"  {titulo}")
    print(sep)
    # Encabezado
    print("".join(c.rjust(COL_W) for c in cols))
    print(sep2)
    for f in filas:
        print("".join(str(v).rjust(COL_W) for v in f.values()))
    print(sep)

imprimir_tabla(filas_orig, f"REFRIGERANTE ORIGINAL — {REFRIGERANTE}  |  tubería {tuberia}\"")
imprimir_tabla(filas_r290, f"R-290 (propano)  |  tubería {tuberia}\"")

# ============================================================
# EXPORTAR A EXCEL (.xlsx) — dos hojas en un mismo archivo
# ============================================================

import pathlib
import openpyxl
from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side, numbers)

def exportar_excel(filas_orig, filas_r290, refrigerante, tuberia):
   
    # Colores
    AZUL_OSC  = "1F3864"   # fondo encabezado — azul marino
    AZUL_CLAR = "D9E1F2"   # fila alternada
    VERDE_OSC = "1D6038"   # fondo encabezado hoja R-290
    VERDE_CLAR= "E2EFDA"   # fila alternada R-290

    borde_fino = Border(
        left  =Side(style="thin"),
        right =Side(style="thin"),
        top   =Side(style="thin"),
        bottom=Side(style="thin"),
    )

    def escribir_hoja(ws, filas, color_cab, color_alt, titulo_hoja):
        if not filas:
            return
        cols = list(filas[0].keys())

        # --- Fila de título ---
        ws.merge_cells(start_row=1, start_column=1,
                       end_row=1,   end_column=len(cols))
        celda_tit = ws.cell(row=1, column=1, value=titulo_hoja)
        celda_tit.font      = Font(name="Calibri", bold=True, size=12, color="FFFFFF")
        celda_tit.fill      = PatternFill("solid", fgColor=color_cab)
        celda_tit.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 20

        # --- Fila de encabezados de columna ---
        for c, nombre in enumerate(cols, start=1):
            cel = ws.cell(row=2, column=c, value=nombre)
            cel.font      = Font(name="Calibri", bold=True, size=10, color="FFFFFF")
            cel.fill      = PatternFill("solid", fgColor=color_cab)
            cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cel.border    = borde_fino
        ws.row_dimensions[2].height = 30

        # --- Filas de datos ---
        for fila_idx, fila in enumerate(filas, start=3):
            usar_alt = (fila_idx % 2 == 0)
            fill_fila = PatternFill("solid", fgColor=color_alt) if usar_alt else None

            for c, (clave, valor) in enumerate(fila.items(), start=1):
                cel = ws.cell(row=fila_idx, column=c, value=valor)
                cel.font      = Font(name="Calibri", size=10)
                cel.alignment = Alignment(horizontal="center", vertical="center")
                cel.border    = borde_fino
                if fill_fila:
                    cel.fill = fill_fila

                # Formato numérico según columna
                if "kW" in clave:
                    cel.number_format = "0.0"
                elif "g/s" in clave or "m_ref" in clave:
                    cel.number_format = "0.000"
                elif "W/m²K" in clave or "U [" in clave:
                    cel.number_format = "0.00"
                elif "Pa" in clave:
                    cel.number_format = "0.0"
                elif "m²" in clave:
                    cel.number_format = "0.0000"
                elif "%" in clave:
                    cel.number_format = "0.00"
                elif "L_o" in clave:
                    cel.number_format = "0.000"

        # --- Autoajuste de ancho de columnas ---
        for c, nombre in enumerate(cols, start=1):
            max_ancho = len(nombre)
            for fila in filas:
                val = str(list(fila.values())[c - 1])
                max_ancho = max(max_ancho, len(val))
            ws.column_dimensions[
                openpyxl.utils.get_column_letter(c)
            ].width = max_ancho + 4

    # --- Crear libro ---
    wb = openpyxl.Workbook()

    # Hoja 1 — refrigerante original
    ws1 = wb.active
    ws1.title = refrigerante
    escribir_hoja(
        ws1, filas_orig, AZUL_OSC, AZUL_CLAR,
        f"Análisis paramétrico — {refrigerante}  |  Tubería {tuberia}\"  |  Q_ref 1–10 kW"
    )

    # Hoja 2 — R-290
    ws2 = wb.create_sheet(title="R-290")
    escribir_hoja(
        ws2, filas_r290, VERDE_OSC, VERDE_CLAR,
        f"Análisis paramétrico — R-290 (propano)  |  Tubería {tuberia}\"  |  Q_ref 1–10 kW"
    )

    # --- Guardar ---
    nombre = f"tabla_retrofit_{refrigerante}_vs_R290_tuberia{tuberia.replace('/','')}.xlsx"
    path   = pathlib.Path(nombre)
    wb.save(path)
    print(f"\n  Excel guardado: {path.resolve()}")
    return path

exportar_excel(filas_orig, filas_r290, REFRIGERANTE, tuberia)

print("  Listo.\n")
