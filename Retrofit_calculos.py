#============================================================
# CALCULADORA DE RETROFIT — REFRIGERANTES FLUORADOS → R-290 | 
#============================================================
"""
ENTRADAS DEL USUARIO (bloque final del script):
------------------------------------------------
  REFRIGERANTE  str    Nombre CoolProp: "R134a","R22","R404A","R507A","R290"
  T_evap        float  Temperatura de evaporación            [°C]
  x_in          float  Calidad del vapor a la entrada        [-]  0 < x < 1
  x_out         float  Calidad del vapor a la salida         [-]  0 < x < 1
  Q_ref         float  Capacidad frigorífica del evaporador  [W]

  -- Lado aire --
  T_air_in      float  Temperatura del aire a la entrada     [°C]
  T_air_out     float  Temperatura del aire a la salida      [°C]
  u_max         float  Velocidad máxima del aire (contracción) [m/s]

  -- Geometría del evaporador (tubo y aleta) --
  tuberia       str    Diámetro nominal comercial: "3/8", "1/2" o "5/8"  [pulg]
                       Los diámetros D_ext y D_int se asignan automáticamente:
                         3/8" → D_ext=12.70 mm, D_int=10.211 mm
                         1/2" → D_ext=15.875 mm, D_int=13.386 mm
                         5/8" → D_ext=19.05 mm,  D_int=16.561 mm
  N_T           int    Número de tubos por fila              [-]
  N_f           int    Número de filas de tubos              [-]
  L_o           float  Longitud de los tubos                 [m]
  th            float  Espesor de aleta                      [m]
  Fp            float  Paso de aleta (fin pitch)             [m]
  orientacion   str    "horizontal" o "vertical"

DIMENSIONAMIENTO AUTOMÁTICO A PARTIR DE A_lmdt:
------------------------------------------------
  La función dimensionar_geometria() estima N_T, N_f y L_o
  a partir del área requerida por LMDT, dado un St fijo y
  restricciones de diseño (L_max, N_T_max, N_f_max).

TODAS LAS SALIDAS QUE PUEDE CALCULAR:
---------------------------------
  props         dict   14 propiedades termodinámicas del refrigerante
  aire          dict   6 propiedades del aire (ρ,cp,μ,k,Pr,ν)
  alpha_in      float  Fracción de vacío — entrada           [-]
  alpha_out     float  Fracción de vacío — salida            [-]
  G             float  Velocidad másica superficial          [kg/m²s]
  m_dot         float  Flujo másico de refrigerante          [kg/s]
  V_tot         float  Volumen interno del evaporador        [m³]
  Area_ext      float  Área exterior total del evaporador    [m²]
  m_ref_g       float  Masa de refrigerante en evap.         [g]
  dP_acel       float  Caída de presión por aceleración      [Pa]
  dP_fric       float  Caída de presión friccional (Grönnerud) [Pa]
  dP_total      float  Caída de presión total                [Pa]
  h_LO          float  Coeficiente monofásico líquido         [W/m²K]
  h_tp          float  Coeficiente interno bifásico (Shah)   [W/m²K]
  Re_Dc         float  Reynolds basado en diámetro con aleta [-]
  j             float  Factor j de Colburn (Gray & Webb 1986)[-]
  h_ext         float  Coeficiente externo lado aire          [W/m²K]
  U_global      float  Coeficiente global de transferencia   [W/m²K]
  delta_Tml     float  DMLT                                  [K]
  L_lmdt        float  Longitud calculada por LMDT           [m]
  A_lmdt        float  Área requerida  Q = U·A·ΔT_lm        [m²]
  margen_area   float  (Area_ext - A_lmdt) / A_lmdt × 100   [%]
  N_T_dim       int    Tubos por fila — dimensionamiento LMDT [-]
  N_f_dim       int    Filas de tubos — dimensionamiento LMDT [-]
  L_o_dim       float  Longitud de tubos — dimensionamiento  [m]
"""

import math
import warnings
from CoolProp.CoolProp import PropsSI

# ===========================================================
# TABLAS DE PROPIEDADES CRÍTICAS Y MASAS MOLECULARES
# ===========================================================
P_CRIT = {
    "R290":  42.48,   # [bar]
    "R507A": 37.90,
    "R22":   49.80,
    "R134a": 40.67,
    "R404A": 37.32,
}

PM = {
    "R290":  44.097,  # [g/mol]
    "R507A": 98.900,
    "R22":   86.500,
    "R134a": 102.000,
    "R404A": 97.600,
}

# ===========================================================
# CATÁLOGO DE TUBERÍAS COMERCIALES
# ===========================================================

TUBERIAS_COMERCIALES = {
    "1/4": (0.009525, 0.007747),   # 1/4"  → 9.525 mm ext | 7.747 mm int
    "3/8": (0.012700, 0.010211),   # 3/8"  → 12.70 mm ext | 10.211 mm int
    "1/2": (0.015875, 0.013386),   # 1/2"  → 15.875 mm ext | 13.386 mm int
    "5/8": (0.019050, 0.016561),   # 5/8"  → 19.05 mm ext  | 16.561 mm int
}

def seleccionar_tuberia(nominal: str) -> tuple:
   
    if nominal not in TUBERIAS_COMERCIALES:
        opciones = ", ".join(f'"{k}"' for k in TUBERIAS_COMERCIALES)
        raise ValueError(
            f"Tubería '{nominal}' no reconocida. "
            f"Opciones válidas: {opciones}."
        )
    D_ext, D_int = TUBERIAS_COMERCIALES[nominal]
    esp_pared    = (D_ext - D_int) / 2.0
    return D_ext, D_int, esp_pared

# ===========================================================
# 1. PROPIEDADES TERMODINÁMICAS
# ===========================================================

def obtener_propiedades(T_evap: float, REFRIGERANTE: str) -> dict:
    
    T_Ke = T_evap + 273.15          # °C → K  (corrección: variable local T_K)

    props = {
        "rho_l":      PropsSI("D",       "T", T_Ke, "Q", 0, REFRIGERANTE),
        "rho_g":      PropsSI("D",       "T", T_Ke, "Q", 1, REFRIGERANTE),
        "mu_l":       PropsSI("V",       "T", T_Ke, "Q", 0, REFRIGERANTE),
        "mu_g":       PropsSI("V",       "T", T_Ke, "Q", 1, REFRIGERANTE),
        "k_l":        PropsSI("L",       "T", T_Ke, "Q", 0, REFRIGERANTE),
        "h_fg":      (PropsSI("H",       "T", T_Ke, "Q", 1, REFRIGERANTE)
                    - PropsSI("H",       "T", T_Ke, "Q", 0, REFRIGERANTE)),
        "h_out_evap": PropsSI("H",       "T", T_Ke, "Q", 1, REFRIGERANTE),
        "h_in_evap":  PropsSI("H",       "T", T_Ke, "Q", 0, REFRIGERANTE),
        "Pr_l":       PropsSI("PRANDTL", "T", T_Ke, "Q", 0, REFRIGERANTE),
        "P_sat":      PropsSI("P",       "T", T_Ke, "Q", 0, REFRIGERANTE),
        "P_crit":     P_CRIT[REFRIGERANTE] * 1e5,
        "p_r":        PropsSI("P",       "T", T_Ke, "Q", 0, REFRIGERANTE)
                      / (P_CRIT[REFRIGERANTE] * 1e5),   # corrección: dividir entre Pa, no bar
        "M":          PM[REFRIGERANTE],
    }
    return props


def propiedades_aire(T_air: float, P_Pa: float = 101325.0) -> dict:
    
    T_Ka  = T_air + 273.15          # °C → K  (corrección: conversión explícita)
    fluid = "Air"

    rho = PropsSI("D",       "T", T_Ka, "P", P_Pa, fluid)
    cp  = PropsSI("Cpmass",  "T", T_Ka, "P", P_Pa, fluid)
    mu  = PropsSI("V",       "T", T_Ka, "P", P_Pa, fluid)
    k   = PropsSI("L",       "T", T_Ka, "P", P_Pa, fluid)
    Pr  = PropsSI("Prandtl", "T", T_Ka, "P", P_Pa, fluid)
    nu  = mu / rho

    return dict(rho=rho, cp=cp, mu=mu, k=k, Pr=Pr, nu=nu)


# ===========================================================
# 2. FRACCIÓN DE VACÍO Y MASA DE REFRIGERANTE
# ===========================================================

def void_fraction_zivi(x: float, rho_l: float, rho_g: float) -> float:
   
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    alpha = 1.0 / (1.0 + ((1.0 - x) / x) * (rho_g / rho_l) ** (2.0 / 3.0))
    return alpha


def masa_refrigerante(alpha: float, rho_g: float, rho_l: float, V_tot: float) -> float:
    
    rho_mean  = alpha * rho_g + (1.0 - alpha) * rho_l
    m_ref     = rho_mean * V_tot * 1000.0          # kg → g
    return m_ref


# ===========================================================
# 3. FLUJO MÁSICO
# ===========================================================

def flujo_masico(Q_ref: float, h_out_evap: float, h_in_evap: float) -> float:
    
    delta_h = h_out_evap - h_in_evap
    if delta_h <= 0:
        raise ValueError("h_out_evap debe ser mayor que h_in_evap.")
    return Q_ref / delta_h

# ===========================================================
# 3. GEOMETRIA DEL EVAPORADOR
# ===========================================================

def geometria_evaporador(N_T: int, N_f: int, L_o: float, D_ext: float,
                         th: float = 0.0, Fp: float = 0.0,St: float = None) -> tuple:
    
    # Volumen interno (lado refrigerante)
    V_tot = N_T * N_f * L_o * math.pi * (D_ext / 2.0) ** 2

    # --- Sin datos de aleta: solo tubos (modo legacy) ---
    if th <= 0 or Fp <= 0:
        A_tubos  = N_T * N_f * math.pi * D_ext * L_o
        return V_tot, A_tubos, A_tubos, 0.0, 0

    # Paso transversal (ancho de la aleta rectangular)
    if St is None:
        St = D_ext * 1.25

    # Número de aletas a lo largo de L_o
    N_aletas = int(L_o / Fp)          # entero conservador

    # -----------------------------------------------------------------
    # Área de aletas 
    # -----------------------------------------------------------------
    # La aleta plana CONTINUA es una plancha que cubre todos los tubos del banco:
    #   ancho = N_T × St  (dirección perpendicular al flujo)
    #   fondo = N_f × Sl  (dirección del flujo, Sl ≈ St para banco cuadrado)
    # Para banco cuadrado se asume Sl = St.
    ancho_aleta  = N_T * St                                    # ancho total de la aleta [m]
    fondo_aleta  = N_f * St                                    # profundidad de la aleta  [m]
    A_cara_bruta = ancho_aleta * fondo_aleta                   # área bruta de una cara   [m²]
    A_collares   = N_T * N_f * math.pi * (D_ext / 2.0) ** 2  # agujeros de tubos         [m²]
    A_cara_neta  = A_cara_bruta - A_collares                   # área útil de una cara     [m²]
    A_aletas     = N_aletas * 2.0 * A_cara_neta               # dos caras × N aletas      [m²]

    # --- Área de tubos expuesta (longitud de tubo entre aletas) ---
    L_exp    = L_o - N_aletas * th                             # longitud sin aleta [m]
    A_tubos  = N_T * N_f * math.pi * D_ext * max(L_exp, 0.0)

    Area_ext = A_tubos + A_aletas
    return V_tot, Area_ext, A_tubos, A_aletas, N_aletas

def flujo_de_calor(Area_ext:float, Q_ref:float )-> float:

    q_flux = Q_ref/Area_ext
    return q_flux

# ===========================================================
# 4. CAÍDAS DE PRESIÓN
# ===========================================================

def caida_presion_aceleracion_zivi(x_in: float, x_out: float,rho_l: float, rho_g: float,D_int: float,
                                    m_dot: float,alpha_in: float = None,alpha_out: float = None) -> tuple:
    
    if alpha_in is None:
        alpha_in  = void_fraction_zivi(x_in,  rho_l, rho_g)
    if alpha_out is None:
        alpha_out = void_fraction_zivi(x_out, rho_l, rho_g)

    # Velocidad másica superficial
    A_transv = math.pi * (D_int / 2.0) ** 2
    G        = m_dot / A_transv

    def momentum_flux(x, alpha):
        tg = x ** 2          / (rho_g * alpha)           if alpha > 0 else 0.0
        tl = (1.0 - x) ** 2 / (rho_l * (1.0 - alpha))   if alpha < 1 else 0.0
        return tg + tl

    dP_acel = G ** 2 * (momentum_flux(x_out, alpha_out)
                       - momentum_flux(x_in,  alpha_in))
    return dP_acel, G


def caida_presion_gronnerud(m_dot: float, D: float, L: float, rho_l: float, rho_g: float,
                            mu_l: float,  mu_g: float, x_in: float,  x_out: float, g_grav: float = 9.81) -> tuple:
    
    G     = m_dot / (math.pi * (D / 2.0) ** 2)
    Re_lo = G * D / mu_l
    f_lo  = 0.3164 * Re_lo ** (-0.25)                    # Blasius
    dP_L  = f_lo * (2.0 * L / D) * (G ** 2) / rho_l     # Darcy-Weisbach monofásico

    Fr_lo = G ** 2 / (rho_l ** 2 * g_grav * D)
    f_Fr  = (Fr_lo ** 0.3
             + 0.0055 * (math.log(1.0 / Fr_lo)) ** 2) if Fr_lo > 0 else 0.0

    x_avg  = (x_in + x_out) / 2.0
    dP_Fr  = f_Fr * (x_avg + 4.0 * (x_avg ** 1.8
                                    - x_avg ** 10 * f_Fr ** 0.5))
    Phi_gd = 1.0 + dP_Fr * ((rho_l / rho_g) * (mu_g / mu_l) ** 0.25 - 1.0)

    dP_fric = Phi_gd * dP_L

    return dP_fric, G


# ---------------------------------------------------------------------------
# 4.2  CAÍDA DE PRESIÓN FRICCIONAL — Müller-Steinhagen & Heck (1986)
#       Usada exclusivamente para R-290
# ---------------------------------------------------------------------------

def factor_friccion_darcy(Re: float) -> float:
    
    if Re < 2300:
        return 64.0 / Re
    return 0.3164 * Re ** (-0.25)


def caida_presion_muller_steinhagen_heck(G: float, D: float, L: float,rho_l: float, rho_g: float, 
                                         mu_l: float, mu_g: float,x: float) -> float:
    
    Re_l = G * D / mu_l
    Re_g = G * D / mu_g

    f_l = factor_friccion_darcy(Re_l)
    f_g = factor_friccion_darcy(Re_g)

    # Gradientes de presión monofásicos [Pa/m]
    dPdz_L = 2.0 * f_l * G ** 2 / (D * rho_l)
    dPdz_G = 2.0 * f_g * G ** 2 / (D * rho_g)

    # Gradiente bifásico de Müller-Steinhagen & Heck [Pa/m]
    dPdz_2ph = (
        (dPdz_L + 2.0 * (dPdz_G - dPdz_L) * x) * (1.0 - x) ** (1.0 / 3.0)
        + dPdz_G * x ** 3
    )

    dP_fric = dPdz_2ph * L
    return dP_fric


def caida_presion_total(dP_fric: float, dP_acel: float,
                        dP_grav: float = 0.0) -> float:
   
    return dP_fric + dP_acel + dP_grav                    #Para tuberías horizontales dP_grav = 0 (defecto).


# ===========================================================
# 5. COEFICIENTES DE CONVECCIÓN
# ===========================================================

# -----------------------------------------------------------
# 5.1  Lado refrigerante — Shah (1982)
# -----------------------------------------------------------

def h_lo_solo_liquido(G: float, D: float,
                      mu_l: float, k_l: float, Pr_l: float) -> float:
    
    Re_lo = G * D / mu_l
    Nu    = 0.023 * Re_lo ** 0.8 * Pr_l ** 0.4
    return Nu * k_l / D


def ht_shah(G: float, D: float,
            mu_l: float, k_l: float, Pr_l: float,
            rho_l: float, rho_g: float,
            q_flux: float, h_fg: float, x: float,
            Fr_l: float = None,
            orientacion: str = "horizontal",
            F_factor: float = 15.0) -> tuple:
    
    h_LO = h_lo_solo_liquido(G, D, mu_l, k_l, Pr_l)
    Bo   = q_flux / (G * h_fg)

    x = max(1e-6, min(x, 1.0 - 1e-6))
    Co = ((rho_g / rho_l) ** 0.5) * ((1.0 - x) / x) ** 0.8

    if orientacion.lower() == "vertical":
        N = Co
    else:
        if Fr_l is None:
            Fr_l = G ** 2 / (rho_l ** 2 * 9.81 * D)
        N = 0.38 * Fr_l ** (-0.3) * Co

    psi_cb = 1.8 / (Co ** 0.8)

    if N > 1.0:
        psi_nb = max(230.0 * Bo ** 0.5, 1.0 + 4.6 * Bo ** 0.5)
    elif 0.1 < N <= 1.0:
        psi_nb = F_factor * Bo ** 0.5 * math.exp(2.74 * N ** (-0.10))
    else:
        psi_nb = F_factor * Bo ** 0.5 * math.exp(2.74 * N ** (-0.15))

    h_tp = max(psi_cb, psi_nb) * h_LO
    return h_tp, h_LO


# -----------------------------------------------------------
# 5.2  Lado aire — Gray & Webb (1986)
# -----------------------------------------------------------

def reynolds_collar(u_max: float, Dc: float, nu: float) -> float:
   
    return u_max * Dc / nu


def factor_j_gray_webb(Re_Dc: float, St: float, Sl: float,
                        s: float, Dc: float, N: int) -> float:
    
    if not (500 <= Re_Dc <= 24700):
        warnings.warn(
            f"Re_Dc = {Re_Dc:.1f} fuera del rango de validez [500, 24 700] "
            "de Gray & Webb (1986). Resultado es extrapolación.",
            UserWarning, stacklevel=2,)

    # Factor j para N >= 4 filas (ecuación base)
    j4 = (0.14* Re_Dc ** (-0.328)* (St / Sl) ** (-0.502)* (s / Dc) ** 0.0312)

    if N >= 4:
        return j4

    # Corrección para N < 4 filas
    factor = (0.991* (2.24 * Re_Dc ** (-0.092) * (N / 4.0) ** (-0.031)) ** (0.607 * (4 - N)))

    return j4 * factor


def factor_f_gray_webb(Re_Dc: float, St: float, Dc: float) -> float:
    
    return 0.508 * Re_Dc ** (-0.521) * (St / Dc) ** 1.318


def h_externo_colburn(j: float, rho: float, cp: float,
                      u_max: float, Pr: float) -> float:
    
    
    return j * rho * cp * u_max * Pr ** (-2.0 / 3.0)


def coeficiente_global_U(h_tp: float, h_ext: float) -> float:
   
    return 1.0 / (1.0 / h_tp + 1.0 / h_ext)

# ===========================================================
# 6. MÉTODO LMDT — DIMENSIONAMIENTO
# ===========================================================

def lmdt(T_in_cal: float, T_out_cal: float,
         T_in_frio: float, T_out_frio: float) -> float: 
    
    dT1 = T_in_cal  - T_out_frio
    dT2 = T_out_cal - T_in_frio
    if abs(dT1 - dT2) < 1e-9:
        return dT1
    if dT1 <= 0 or dT2 <= 0:
        raise ValueError( f"Diferencias de temperatura no válidas: dT1={dT1:.3f}, dT2={dT2:.3f}. "
            "Revise el orden de los fluidos o las temperaturas.")
    
    return (dT1 - dT2) / math.log(dT1 / dT2)

def longitud_intercambiador_lmdt(Q: float, U_global: float,
                                 D: float, delta_T_ml: float) -> float:
   
    denom = U_global * math.pi * D * delta_T_ml
    if denom <= 0:
        raise ValueError("El denominador de LMDT es ≤ 0. Revise U, D y ΔT_ml.")
    return Q / denom


def area_externa_lmdt(Q_ref: float, U_global: float, delta_Tml: float) -> float:
    
    denom = U_global * delta_Tml
    if denom <= 0:
        raise ValueError(
            f"El denominador U·ΔT_lm = {denom:.6f} es ≤ 0. "
            "Revise U_global y delta_Tml."
        )
    return Q_ref / denom

# ===========================================================
# 6.1  DIMENSIONAMIENTO GEOMÉTRICO DESDE A_lmdt
# ===========================================================

def dimensionar_geometria(
    A_req:   float,
    D_ext:   float,
    th:      float,
    Fp:      float,
    St:      float,
    L_max:   float = 2.0,
    N_T_max: int   = 20,
    N_f_max: int   = 8,
    margen:  float = 0.10,
) -> tuple:
   
    A_objetivo = A_req * (1.0 + margen)   # área con margen de seguridad

    mejor     = None
    mejor_L   = float("inf")
    mejor_ok  = False

    for N_f in range(1, N_f_max + 1):
        for N_T in range(1, N_T_max + 1):

            # ---- Área por metro de longitud de tubo ----
            # Aletas: una aleta plana cubre todo el banco (N_T × St) × (N_f × St)
            # Nº aletas por metro = 1 / Fp
            ancho_aleta = N_T * St
            fondo_aleta = N_f * St
            A_cara_bruta = ancho_aleta * fondo_aleta
            A_collares   = N_T * N_f * math.pi * (D_ext / 2.0) ** 2
            A_cara_neta  = A_cara_bruta - A_collares

            # Área de aleta por metro [m²/m]
            # Nº de aletas por metro = 1/Fp ; cada aleta tiene 2 caras
            A_aleta_pm   = (2.0 * A_cara_neta) / Fp

            # Área de tubo expuesta por metro (longitud entre aletas)
            # fracción expuesta = (Fp - th) / Fp
            A_tubo_pm    = N_T * N_f * math.pi * D_ext * (Fp - th) / Fp

            A_por_metro  = A_aleta_pm + A_tubo_pm   # [m²/m]

            if A_por_metro <= 0:
                continue

            L_necesaria = A_objetivo / A_por_metro   # longitud de tubo [m]
            # Redondear al centímetro superior para ser conservadores
            L_necesaria = math.ceil(L_necesaria * 100) / 100.0

            es_viable = L_necesaria <= L_max

            # Guardar si es mejor que la candidata actual
            if es_viable and not mejor_ok:
                # Primera solución viable encontrada
                mejor    = (N_T, N_f, L_necesaria)
                mejor_L  = L_necesaria
                mejor_ok = True
            elif es_viable and mejor_ok and L_necesaria < mejor_L:
                mejor    = (N_T, N_f, L_necesaria)
                mejor_L  = L_necesaria
            elif not mejor_ok and L_necesaria < mejor_L:
                # Sin solución viable aún; guardar la de menor L
                mejor    = (N_T, N_f, L_necesaria)
                mejor_L  = L_necesaria

    if mejor is None:
        raise RuntimeError("No se encontró ninguna combinación geométrica válida.")

    N_T_dim, N_f_dim, L_o_dim = mejor

    # Área real con la geometría elegida (usando geometria_evaporador)
    _, A_real, _, _, _ = geometria_evaporador(N_T_dim, N_f_dim, L_o_dim, D_ext, 
                                              th=th, Fp=Fp, St=N_T_dim * St / N_T_dim)

    return N_T_dim, N_f_dim, L_o_dim, A_real, mejor_ok


# ===========================================================
# 6.2  DIMENSIONAMIENTO GEOMÉTRICO CON LONGITUD FIJA
#      (variante de dimensionar_geometria: L_o es constante y
#       se buscan N_T y N_f para cubrir el área requerida)
# ===========================================================

def dimensionar_geometria_L_fija(
    A_req:   float,
    D_ext:   float,
    th:      float,
    Fp:      float,
    St:      float,
    L_fija:  float,
    N_T_max: int   = 20,
    N_f_max: int   = 8,
    margen:  float = 0.10,
) -> tuple:
    """
    Variante de dimensionar_geometria() para LONGITUD DE TUBO FIJA.

    A diferencia de dimensionar_geometria() (que busca la longitud L_o
    mínima dejando N_T y N_f libres), aquí L_o se fija en L_fija y se
    recorren todas las combinaciones de N_T (tubos por fila, 1..N_T_max)
    y N_f (filas, 1..N_f_max) para encontrar la geometría MÁS COMPACTA
    (menor N_T × N_f) que alcanza el área objetivo (A_req con margen de
    sobredimensionamiento). Así, al cambiar Q_ref en una tabla paramétrica,
    la longitud del evaporador se mantiene constante y lo que varía es el
    número de tubos por fila y de filas.

    Devuelve:
        N_T_dim, N_f_dim, L_o_dim (= L_fija), A_real, dim_ok
        dim_ok = True  si alguna combinación N_T ≤ N_T_max, N_f ≤ N_f_max
                       alcanza el área objetivo con L_fija.
                 False si ni siquiera con N_T_max y N_f_max se alcanza esa
                       área (se devuelve la combinación de mayor área
                       posible, para que el usuario sepa cuánto le falta).
    """
    A_objetivo = A_req * (1.0 + margen)

    mejor      = None
    mejor_area = -float("inf")
    mejor_ok   = False
    mejor_n    = float("inf")   # N_T × N_f de la mejor solución viable

    for N_f in range(1, N_f_max + 1):
        for N_T in range(1, N_T_max + 1):

            _, A_real, _, _, _ = geometria_evaporador(
                N_T, N_f, L_fija, D_ext, th=th, Fp=Fp, St=St
            )

            n_tubos   = N_T * N_f
            es_viable = A_real >= A_objetivo

            if es_viable:
                # Preferir el menor número total de tubos; en caso de
                # empate, el área más ajustada (menos sobredimensionada).
                if (not mejor_ok
                        or n_tubos < mejor_n
                        or (n_tubos == mejor_n and A_real < mejor_area)):
                    mejor      = (N_T, N_f)
                    mejor_area = A_real
                    mejor_n    = n_tubos
                    mejor_ok   = True
            elif not mejor_ok and A_real > mejor_area:
                # Todavía sin solución viable: guardar la de mayor área
                mejor      = (N_T, N_f)
                mejor_area = A_real

    if mejor is None:
        raise RuntimeError("No se encontró ninguna combinación N_T×N_f válida.")

    N_T_dim, N_f_dim = mejor
    _, A_real, _, _, _ = geometria_evaporador(
        N_T_dim, N_f_dim, L_fija, D_ext, th=th, Fp=Fp, St=St
    )

    return N_T_dim, N_f_dim, L_fija, A_real, mejor_ok


# ===========================================================
# 7. FUNCIÓN MAESTRA
# ===========================================================

def calcular_retrofit(
    # -- Refrigerante --
    REFRIGERANTE: str,
    T_evap:       float,
    x_in:         float,
    x_out:        float,
    Q_ref:        float,
    q_flux:       float,
    
    # -- Aire --
    T_air_in:     float,
    T_air_out:    float,
    u_max:        float,
    # -- Geometría --
    # Selección de tubería comercial: "3/8", "1/2" o "5/8" [pulgadas]
    # Si se especifica, D_ext y esp_pared se asignan automáticamente.
    tuberia:      str   = None,
    # Valores manuales (solo si tuberia=None)
    D_ext:        float = None,
    esp_pared:    float = None,
    N_T:          int   = 6,
    N_f:          int   = 4,
    L_o:          float = 0.6,
    th:           float = 0.0015,
    Fp:           float = 0.025,
    # -- Pasos del banco (Gray & Webb) --
    St:           float = None,
    Sl:           float = None,
    orientacion:  str   = "horizontal",
    # -- Dimensionamiento automático desde A_lmdt --
    auto_dim:     bool  = True,    # True → calcula N_T, N_f, L_o óptimos
    L_max:        float = 2.0,     # longitud máxima admisible [m] (modo L variable)
    L_fija:       float = None,    # si se especifica, L_o queda FIJA en este valor
                                    # y se buscan N_T y N_f para cubrir el área [m]
    N_T_max:      int   = 20,      # tubos por fila máximo
    N_f_max:      int   = 8,       # filas máximo
    margen_dim:   float = 0.10,    # margen de sobredimensionamiento (10 %)
    verbose:      bool  = True,
) -> dict:
    
    # -------------------------------------------------------
    # 0a. Selección de tubería comercial
    # -------------------------------------------------------
    if tuberia is not None:
        D_ext, D_int_cat, esp_pared = seleccionar_tuberia(tuberia)
        D_int = D_int_cat
    else:
        if D_ext is None or esp_pared is None:
            raise ValueError(
                "Debe especificar 'tuberia' (\"1/4\", \"3/8\", \"1/2\" o \"5/8\") "
                "o bien 'D_ext' y 'esp_pared' manualmente."
            )
        D_int = D_ext - 2.0 * esp_pared

    Dc = D_ext + 2.0 * th          # diámetro de collar (Gray & Webb)

    # Pasos geométricos estimados a partir de la geometría del evaporador.
    St = St if St is not None else max(D_ext * 2.0, 0.020)
    Sl = Sl if Sl is not None else St
    s  = Fp - th               # espaciado libre entre aletas [m]

    # -------------------------------------------------------
    # 1. Propiedades termodinámicas
    # -------------------------------------------------------
    props = obtener_propiedades(T_evap, REFRIGERANTE)
    aire  = propiedades_aire(T_air_in)

    rho_l = props["rho_l"];  rho_g = props["rho_g"]
    mu_l  = props["mu_l"];   mu_g  = props["mu_g"]
    k_l   = props["k_l"];    Pr_l  = props["Pr_l"]
    h_fg  = props["h_fg"]
    h_out = props["h_out_evap"]
    h_in  = props["h_in_evap"]

    # -------------------------------------------------------
    # 2. Fracción de vacío (entrada y salida)
    # -------------------------------------------------------
    alpha_in  = void_fraction_zivi(x_in,  rho_l, rho_g)
    alpha_out = void_fraction_zivi(x_out, rho_l, rho_g)
    x_avg     = (x_in + x_out) / 2.0

    # -------------------------------------------------------
    # 3. Flujo másico
    # -------------------------------------------------------
    m_dot = flujo_masico(Q_ref, h_out, h_in)

    # -------------------------------------------------------
    # 4a. Geometría inicial (con N_T, N_f, L_o del usuario)
    #     necesaria para estimar q_flux → h_tp → U → A_lmdt
    # -------------------------------------------------------
    V_tot0, Area_ext0, _, _, _ = geometria_evaporador(
        N_T, N_f, L_o, D_ext, th=th, Fp=Fp, St=St
    )
    q_flux_0 = flujo_de_calor(Area_ext0, Q_ref)

    # -------------------------------------------------------
    # 5a. Coeficientes de convección (con geometría inicial)
    # -------------------------------------------------------
    dP_acel_0, G = caida_presion_aceleracion_zivi(
        x_in, x_out, rho_l, rho_g, D_int, m_dot, alpha_in, alpha_out,
    )

    h_tp_0, h_LO_0 = ht_shah(
        G, D_int, mu_l, k_l, Pr_l, rho_l, rho_g,
        q_flux_0, h_fg, x_avg, orientacion=orientacion,
    )

    Re_Dc  = reynolds_collar(u_max, Dc, aire["nu"])
    j      = factor_j_gray_webb(Re_Dc, St, Sl, s, Dc, N_f)
    h_ext  = h_externo_colburn(j, aire["rho"], aire["cp"], u_max, aire["Pr"])
    U_global_0 = coeficiente_global_U(h_tp_0, h_ext)

    # -------------------------------------------------------
    # 5b. LMDT y área requerida (con U estimado)
    # -------------------------------------------------------
    delta_Tml = lmdt(T_air_in, T_air_out, T_evap, T_evap)
    A_lmdt    = area_externa_lmdt(Q_ref, U_global_0, delta_Tml)

    # -------------------------------------------------------
    # 5c. Dimensionamiento automático (opcional)
    # -------------------------------------------------------
    if auto_dim:
        if L_fija is not None:
            # --- Modo longitud fija: N_T y N_f varían ---
            N_T_dim, N_f_dim, L_o_dim, A_real_dim, dim_ok = dimensionar_geometria_L_fija(
                A_lmdt, D_ext, th, Fp, St,
                L_fija=L_fija, N_T_max=N_T_max, N_f_max=N_f_max, margen=margen_dim,
            )
        else:
            # --- Modo original: L_o varía (mínima L que cumple el área) ---
            N_T_dim, N_f_dim, L_o_dim, A_real_dim, dim_ok = dimensionar_geometria(
                A_lmdt, D_ext, th, Fp, St,
                L_max=L_max, N_T_max=N_T_max, N_f_max=N_f_max, margen=margen_dim,
            )
        # Usar geometría dimensionada para cálculo final
        N_T_use, N_f_use, L_o_use = N_T_dim, N_f_dim, L_o_dim
    else:
        N_T_dim, N_f_dim, L_o_dim = N_T, N_f, L_o
        dim_ok  = None
        N_T_use, N_f_use, L_o_use = N_T, N_f, L_o

    # -------------------------------------------------------
    # 4b. Geometría final (con dimensiones definitivas)
    # -------------------------------------------------------
    V_tot, Area_ext, A_tubos, A_aletas, N_aletas = geometria_evaporador(
        N_T_use, N_f_use, L_o_use, D_ext, th=th, Fp=Fp, St=St
    )
    q_flux    = flujo_de_calor(Area_ext, Q_ref)
    alpha_avg = (alpha_in + alpha_out) / 2.0
    m_ref_g   = masa_refrigerante(alpha_avg, rho_g, rho_l, V_tot)

    # -------------------------------------------------------
    # 5c. Caídas de presión (geometría final)
    # -------------------------------------------------------
    dP_acel, G = caida_presion_aceleracion_zivi(
        x_in, x_out, rho_l, rho_g, D_int, m_dot,
        alpha_in, alpha_out,
    )

    if REFRIGERANTE == "R290":
        dP_fric = caida_presion_muller_steinhagen_heck(
            G, D_int, L_o_use, rho_l, rho_g, mu_l, mu_g, x_avg,
        )
        correlacion_dP = "Müller-Steinhagen & Heck (1986)"
    else:
        dP_fric, _ = caida_presion_gronnerud(
            m_dot, D_int, L_o_use, rho_l, rho_g, mu_l, mu_g,
            x_in, x_out,
        )
        correlacion_dP = "Grönnerud (1972)"

    dP_total = caida_presion_total(dP_fric, dP_acel)

    # -------------------------------------------------------
    # 6. Coeficientes de convección (geometría final)
    # -------------------------------------------------------
    h_tp, h_LO = ht_shah(
        G, D_int, mu_l, k_l, Pr_l, rho_l, rho_g,
        q_flux, h_fg, x_avg, orientacion=orientacion,
    )

    Re_Dc  = reynolds_collar(u_max, Dc, aire["nu"])
    j      = factor_j_gray_webb(Re_Dc, St, Sl, s, Dc, N_f_use)
    h_ext  = h_externo_colburn(j, aire["rho"], aire["cp"], u_max, aire["Pr"])
    U_global = coeficiente_global_U(h_tp, h_ext)

    # -------------------------------------------------------
    # 7. LMDT, longitud y área requerida (con U final)
    # -------------------------------------------------------
    delta_Tml = lmdt(T_air_in, T_air_out, T_evap, T_evap)
    L_lmdt    = longitud_intercambiador_lmdt(Q_ref, U_global, D_int, delta_Tml)
    A_lmdt    = area_externa_lmdt(Q_ref, U_global, delta_Tml)
    margen_area = (Area_ext - A_lmdt) / A_lmdt * 100.0

    # -------------------------------------------------------
    # 8. Salida
    # -------------------------------------------------------
    resultados = {
        # Propiedades
        "props":      props,
        "aire":       aire,
        # Fracción de vacío
        "alpha_in":   alpha_in,
        "alpha_out":  alpha_out,
        "alpha_avg":  alpha_avg,
        # Flujo y geometría
        "G":          G,
        "m_dot":      m_dot,
        "D_ext":      D_ext,
        "D_int":      D_int,
        "Dc":         Dc,
        "N_T":        N_T_use,
        "N_f":        N_f_use,
        "L_o":        L_o_use,
        "V_tot":      V_tot,
        "Area_ext":   Area_ext,
        "A_tubos":    A_tubos,
        "A_aletas":   A_aletas,
        "N_aletas":   N_aletas,
        "m_ref_g":    m_ref_g,
        # Caídas de presión
        "dP_acel":       dP_acel,
        "dP_fric":       dP_fric,
        "dP_total":      dP_total,
        "correlacion_dP": correlacion_dP,
        # Coeficientes
        "h_LO":       h_LO,
        "h_tp":       h_tp,
        "Re_Dc":      Re_Dc,
        "j":          j,
        "h_ext":      h_ext,
        "U_global":   U_global,
        # LMDT y dimensionamiento
        "delta_Tml":  delta_Tml,
        "L_lmdt":     L_lmdt,
        "A_lmdt":     A_lmdt,
        "margen_area": margen_area,
        # Dimensionamiento automático
        "N_T_dim":    N_T_dim,
        "N_f_dim":    N_f_dim,
        "L_o_dim":    L_o_dim,
        "dim_ok":     dim_ok,
    }

    if verbose:
        _imprimir_resultados(REFRIGERANTE, T_evap, resultados)

    return resultados


# ===========================================================
# 8. IMPRESIÓN DE RESULTADOS
# ===========================================================

def _imprimir_resultados(refrig: str, T_evap: float, r: dict) -> None:
    sep = "=" * 60
    print(f"\n{sep}")
    print(f"  RETROFIT — {refrig}  |  T_evap = {T_evap} °C")
    print(sep)

    p = r["props"]

    print("\n  [TUBERÍA SELECCIONADA]")
    print(f"    D_ext        = {r['D_ext']*1000:.4f}   mm")
    print(f"    D_int        = {r['D_int']*1000:.4f}   mm")
    print(f"    e_pared      = {(r['D_ext']-r['D_int'])/2*1000:.4f}   mm")

    print(f"\n    P_sat        = {p['P_sat']/1e5:.4f}   bar")
    print(f"    p_r          = {p['p_r']:.4f}   [-]")

    print("\n  [FLUJO Y GEOMETRÍA]")
    print(f"    m_dot        = {r['m_dot']*1000:.4f}   g/s")
    print(f"    N_T (tubos/fila) = {r['N_T']}   [-]")
    print(f"    N_f (filas)      = {r['N_f']}   [-]")
    print(f"    L_o (longitud)   = {r['L_o']:.4f}   m")
    print(f"    V_tot        = {r['V_tot']*1e6:.4f}   cm³")
    print(f"    m_ref        = {r['m_ref_g']:.4f}   g")

    print("\n  [CAÍDAS DE PRESIÓN]")
    print(f"    dP_acel      = {r['dP_acel']:.4f}   Pa")
    print(f"    dP_fric      = {r['dP_fric']:.4f}   Pa  ({r['correlacion_dP']})")
    print(f"    dP_TOTAL     = {r['dP_total']:.4f}   Pa")

    print("\n  [COEFICIENTES DE CONVECCIÓN]")
    print(f"    h_tp (Shah)  = {r['h_tp']:.2f}    W/m²K")
    print(f"    h_ext (G&W)  = {r['h_ext']:.2f}    W/m²K")
    print(f"    U_global     = {r['U_global']:.2f}    W/m²K")

    print("\n  [LMDT — DIMENSIONAMIENTO]")
    print(f"    ΔT_ml        = {r['delta_Tml']:.4f}   K")
    print(f"    A_lmdt       = {r['A_lmdt']:.4f}   m²  (requerida: Q = U·A·ΔT_lm)")
    print(f"    Area_ext     = {r['Area_ext']:.4f}   m²  (real geométrica)")
    margen = r['margen_area']
    estado = "VIABLE ✓" if margen >= 0 else "INSUFICIENTE ✗"
    print(f"    Margen área  = {margen:+.2f} %  → {estado}")

    if r.get("dim_ok") is not None:
        print("\n  [DIMENSIONAMIENTO AUTOMÁTICO desde A_lmdt]")
        ok_txt = "✓ área cubierta" if r["dim_ok"] else "⚠ no alcanza el área — ampliar N_T_max/N_f_max/L"
        print(f"    N_T_dim      = {r['N_T_dim']}   tubos/fila")
        print(f"    N_f_dim      = {r['N_f_dim']}   filas")
        print(f"    L_o_dim      = {r['L_o_dim']:.4f}   m   [{ok_txt}]")

    print(f"{sep}\n")


# ===========================================================
# 9. COMPARATIVA FLUORADO vs R-290
# ===========================================================

def comparar_retrofit(
    REFRIGERANTE_ORIG: str,
    T_evap:    float,
    x_in:      float,
    x_out:     float,
    Q_ref:     float,
    q_flux:    float,
    T_air_in:  float,
    T_air_out: float,
    u_max:     float,
    tuberia:   str   = None,   # "1/4",3/8", "1/2" o "5/8"
    D_ext:     float = None,   # solo si tuberia=None
    esp_pared: float = None,   # solo si tuberia=None
    N_T:       int   = 6,
    N_f:       int   = 4,
    L_o:       float = 0.6,
    th:        float = 0.0015,
    Fp:        float = 0.025,
    St:        float = None,
    Sl:        float = None,
    orientacion: str = "horizontal",
    auto_dim:  bool  = True,
    L_max:     float = 2.0,
    L_fija:    float = None,
    N_T_max:   int   = 20,
    N_f_max:   int   = 8,
    margen_dim: float = 0.10,
) -> tuple:
   
    kwargs_comun = dict(
        T_evap=T_evap, x_in=x_in, x_out=x_out,
        Q_ref=Q_ref, q_flux=q_flux,
        T_air_in=T_air_in, T_air_out=T_air_out, u_max=u_max,
        tuberia=tuberia, D_ext=D_ext, esp_pared=esp_pared,
        N_T=N_T, N_f=N_f, L_o=L_o,
        th=th, Fp=Fp, St=St, Sl=Sl,
        orientacion=orientacion,
        auto_dim=auto_dim, L_max=L_max, L_fija=L_fija,
        N_T_max=N_T_max, N_f_max=N_f_max, margen_dim=margen_dim,
        verbose=False,      # suprimimos el print individual
    )

    print("\n  Calculando refrigerante original…")
    res_orig = calcular_retrofit(REFRIGERANTE=REFRIGERANTE_ORIG, **kwargs_comun)

    print("  Calculando R-290…")
    res_r290 = calcular_retrofit(REFRIGERANTE="R290", **kwargs_comun)

    _imprimir_comparacion(REFRIGERANTE_ORIG, res_orig, res_r290)
    
    return res_orig, res_r290


def _imprimir_comparacion(refrig_orig: str, A: dict, B: dict) -> None:
    """Tabla comparativa lado a lado en consola — todas las variables de salida."""

    W   = 28          # ancho de columna de valores
    SEP = "=" * (28 + W * 2 + 4)
    SEP2= "-" * (28 + W * 2 + 4)

    def fila(etiqueta, val_a, val_b, fmt=".4f", unidad="", mostrar_delta=False):
        va = f"{val_a:{fmt}} {unidad}".strip()
        vb = f"{val_b:{fmt}} {unidad}".strip()
        print(f"  {etiqueta:<28}{va:>{W}}  {vb:>{W}}")
        if mostrar_delta and val_a != 0:
            d = (val_b - val_a) / abs(val_a) * 100
            signo = "▼" if d < 0 else "▲"
            color = ""
            print(f"  {'  └─ variación':<28}{'':>{W}}  {signo} {d:>+.1f} %{'':{W-10}}")

    def seccion(titulo):
        print(f"\n  {SEP2}")
        print(f"  {titulo}")
        print(f"  {SEP2}")

    print(f"\n{SEP}")
    print(f"  ANÁLISIS COMPARATIVO DE RETROFIT")
    print(f"  {'Refrigerante original:':<28}{refrig_orig:>{W}}  {'R-290 (propano)':>{W}}")
    print(SEP)

    pa, pb = A["props"], B["props"]

    seccion("[TUBERÍA COMERCIAL]")
    fila("D_ext",          A["D_ext"]*1e3,    B["D_ext"]*1e3,    ".4f", "mm")
    fila("D_int",          A["D_int"]*1e3,    B["D_int"]*1e3,    ".4f", "mm")

    seccion("[PROPIEDADES DE SATURACIÓN]")
    fila("P_sat",          pa["P_sat"]/1e5,   pb["P_sat"]/1e5,   ".4f", "bar")
    fila("P_crit",         pa["P_crit"]/1e5,  pb["P_crit"]/1e5,  ".4f", "bar")
    fila("p_r (P/P_crit)", pa["p_r"],         pb["p_r"],          ".4f", "[-]")

    seccion("[FRACCIÓN DE VACÍO — Zivi 1964]")
    fila("alpha_in",       A["alpha_in"],      B["alpha_in"],      ".4f", "[-]")
    fila("alpha_out",      A["alpha_out"],     B["alpha_out"],     ".4f", "[-]")
    fila("alpha_avg",      A["alpha_avg"],     B["alpha_avg"],     ".4f", "[-]")

    seccion("[FLUJO Y GEOMETRÍA]")
    fila("ṁ_refrig",      A["m_dot"]*1e3,    B["m_dot"]*1e3,    ".4f", "g/s",    True)
    #fila("N_T (tubos/fila)", A["N_T"],        B["N_T"],           ".0f", "[-]")
    #fila("N_f (filas)",    A["N_f"],          B["N_f"],           ".0f", "[-]")
    #fila("L_o (longitud)", A["L_o"],          B["L_o"],           ".4f", "m")
    fila("V_tot",          A["V_tot"]*1e6,    B["V_tot"]*1e6,    ".4f", "cm³")
    #fila("N_aletas",       A["N_aletas"],      B["N_aletas"],      ".0f", "[-]")
    #fila("A_tubos",        A["A_tubos"],       B["A_tubos"],       ".4f", "m²")
    #fila("A_aletas",       A["A_aletas"],      B["A_aletas"],      ".4f", "m²")
    fila("Area_ext",       A["Area_ext"],      B["Area_ext"],      ".4f", "m²")
    fila("m_ref",          A["m_ref_g"],       B["m_ref_g"],       ".4f", "g",      True)

    seccion("[CAÍDAS DE PRESIÓN]")
    fila("dP_acel (Zivi)",  A["dP_acel"],     B["dP_acel"],       ".3f", "Pa",     True)
    fila("dP_fric",         A["dP_fric"],     B["dP_fric"],       ".3f", "Pa",     True)
    print(f"  {'  correlación usada':<28}"
          f"{A['correlacion_dP']:>{W}}  {B['correlacion_dP']:>{W}}")
    fila("dP_TOTAL",        A["dP_total"],    B["dP_total"],      ".3f", "Pa",     True)

    seccion("[COEFICIENTES DE CONVECCIÓN]")
    fila("h_tp  (Shah)",    A["h_tp"],        B["h_tp"],          ".2f", "W/m²K",  True)
    fila("h_ext (G&W '86)", A["h_ext"],       B["h_ext"],         ".2f", "W/m²K")
    fila("U_global",        A["U_global"],    B["U_global"],      ".2f", "W/m²K",  True)

    seccion("[LMDT — DIMENSIONAMIENTO]")
    fila("ΔT_ml",           A["delta_Tml"],   B["delta_Tml"],     ".4f", "K")
    fila("A_lmdt  (req.)",  A["A_lmdt"],      B["A_lmdt"],        ".4f", "m²",     True)
    fila("Area_ext (real)", A["Area_ext"],     B["Area_ext"],      ".4f", "m²")
    # Veredicto de viabilidad por refrigerante
    def veredicto(r):
        m = r["margen_area"]
        return f"{'VIABLE ✓' if m >= 0 else 'INSUFICIENTE ✗'}  ({m:+.2f} %)"
    va = veredicto(A)
    vb = veredicto(B)
    print(f"  {'Margen área':<28}{va:>{W}}  {vb:>{W}}")

    if A.get("dim_ok") is not None:
        seccion("[DIMENSIONAMIENTO AUTOMÁTICO — N_T, N_f, L_o]")
        fila("N_T_dim",     A["N_T_dim"],     B["N_T_dim"],       ".0f", "tubos/fila")
        fila("N_f_dim",     A["N_f_dim"],     B["N_f_dim"],       ".0f", "filas")
        fila("L_o_dim",     A["L_o_dim"],     B["L_o_dim"],       ".4f", "m")
        for lbl, res in [(refrig_orig, A), ("R-290", B)]:
            ok = res["dim_ok"]
            txt = "✓ área cubierta" if ok else "⚠ no alcanza el área"
            print(f"  {'  └─ ' + lbl + ':':<28}{txt:>{W}}")

    print(f"\n{SEP}\n")

# ===========================================================
# ENTRADA DE DATOS DEL USUARIO 
# ===========================================================

if __name__ == "__main__":

    # -------------------------------------------------------
    # DATOS DEL REFRIGERANTE ORIGINAL (fluorado a reemplazar)
    # -------------------------------------------------------
    # Opciones de refrigerante: "R22", "R134a", "R404A", "R507A"
    REFRIGERANTE = "R507A"   
    T_evap       = -20.0     # temperatura de evaporación          [°C]
    x_in         =  0.20     # calidad entrada al evaporador        [-]
    x_out        =  1.00     # calidad salida (1.0 = vapor saturado)[-]
    Q_ref        =  10000    # capacidad frigorífica                [W]

 # -------------------------------------------------------
    # SELECCIÓN DE TUBERÍA COMERCIAL
    # -------------------------------------------------------
    # Opciones: "1/4", 3/8", "1/2", "5/8"  (pulgadas nominales, ASTM B280)
    
    tuberia      = "5/8"      # <-- cambiar aquí según diseño
    
    #   Tubería   D_ext [mm]   D_int [mm]
    #   1/4"       9.525        7.747   
    #   3/8"      12.700       10.211
    #   1/2"      15.875       13.386
    #   5/8"      19.050       16.561
    
    # -------------------------------------------------------
    # DATOS DEL AIRE
    # -------------------------------------------------------
    T_air_in     = -10.0     # temperatura aire entrada             [°C]
    T_air_out    = -15.0     # temperatura aire salida              [°C]
    u_max        =   2.5     # velocidad máxima en contracción      [m/s]

    # -------------------------------------------------------
    # GEOMETRÍA DE ALETAS (valores de referencia para la 1ª iteración)
    # El dimensionamiento automático calculará N_T, N_f y L_o.
    # -------------------------------------------------------
    th           = 0.0001    # espesor de aleta                     [m]  (0.1 mm típico)
    Fp           = 0.0025    # paso de aleta (fin pitch)            [m]  (2.5 mm típico)
    St           = None      # paso transversal [m] — None → 2 × D_ext
    Sl           = None      # paso longitudinal [m] — None → igual que St
    orientacion  = "horizontal"

    # -------------------------------------------------------
    # PARÁMETROS DE DIMENSIONAMIENTO AUTOMÁTICO
    # -------------------------------------------------------
    auto_dim     = True       # True → calcula N_T, N_f, L_o desde A_lmdt
    L_max        = 1        # longitud máxima de tubo admisible    [m]
    N_T_max      = 6         # máximo tubos por fila
    N_f_max      = 6          # máximo número de filas
    margen_dim   = 0.10       # margen de sobredimensionamiento       [-]  (10 %)

    # Valores de referencia para la geometría inicial
    #(si auto_dim=True se usan solo en la primera estimación de U; los definitivos vienen del dimensionamiento)
    N_T          = 6         # tubos por fila (referencia)
    N_f          = 6         # número de filas (referencia)
    L_o          = 0.5       # longitud tubos (referencia)           [m]

    # q_flux derivado de la geometría de referencia (se recalcula internamente)
    D_ext_ref, _, _ = seleccionar_tuberia(tuberia)
    _, Area_ext_ref, _, _, _ = geometria_evaporador(N_T, N_f, L_o, D_ext_ref, th=th, Fp=Fp)
    q_flux = flujo_de_calor(Area_ext_ref, Q_ref)

    # -------------------------------------------------------
    # COMPARATIVA:  REFRIGERANTE_ORIG  vs  R-290
    # -------------------------------------------------------
    res_orig, res_r290 = comparar_retrofit(
        REFRIGERANTE_ORIG=REFRIGERANTE,
        T_evap=T_evap,
        x_in=x_in,
        x_out=x_out,
        Q_ref=Q_ref,
        q_flux=q_flux,
        T_air_in=T_air_in,
        T_air_out=T_air_out,
        u_max=u_max,
        tuberia=tuberia,
        N_T=N_T,
        N_f=N_f,
        L_o=L_o,
        th=th,
        Fp=Fp,
        St=St,
        Sl=Sl,
        orientacion=orientacion,
        auto_dim=auto_dim,
        L_max=L_max,
        N_T_max=N_T_max,
        N_f_max=N_f_max,
        margen_dim=margen_dim,
    )