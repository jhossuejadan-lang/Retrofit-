import matplotlib.pyplot as plt

# ==========================================================
# DATOS
# ==========================================================

# Eje X (común para todas las curvas)
x = [1,2,3,4,5,6,7,8,9,10]

# Eje Y de cada refrigerante ( insertar valores a graficar para comparar)
R290 = [4,8,12,15,18,24,25,30,36,36]
R22  = [4,8,12,15,18,24,25,30,36,36] 
R404A= [4,8,12,15,18,24,25,30,36,36]
R134a= [4,8,12,15,18,24,25,30,36,36]
R507 = [4,8,12,15,18,24,25,30,36,36]

# ==========================================================
# CONFIGURACIÓN DE LA GRÁFICA
# ==========================================================

plt.figure(figsize=(10,6))

plt.plot(x, R290,
         label="R290",
         color="navy",
         linestyle="-",
         marker="D",
         linewidth=2,
         markersize=5)

plt.plot(x, R22,
         label="R22",
         color="orangered",
         linestyle="--",
         marker="s",
         linewidth=2,
         markersize=5)

plt.plot(x, R404A,
         label="R404A",
         color="green",
         linestyle="-.",
         marker="^",
         linewidth=2,
         markersize=5)

plt.plot(x, R134a,
         label="R134a",
         color="deepskyblue",
         linestyle=":",
         marker="x",
         linewidth=2,
         markersize=6)

plt.plot(x, R507,
         label="R507",
         color="magenta",
         linestyle="-",
         marker="*",
         linewidth=2,
         markersize=7)

# ==========================================================
# TÍTULOS
# ==========================================================

plt.title("NUMERO DE TUBOS VS POTENCIA DE EVAPORADOR",
          fontsize=15,
          fontweight="bold")

plt.xlabel("Potencia del evaporador [kW]", fontsize=12)
plt.ylabel("Numero de tubos [unidades]", fontsize=12)

# ==========================================================
# FORMATO
# ==========================================================

plt.grid(True, linestyle="--", alpha=0.5)

plt.legend(loc="upper center",
           ncol=5,
           fontsize=9)

plt.xlim(0,11)
plt.ylim(0,40)

plt.tight_layout()

plt.show()