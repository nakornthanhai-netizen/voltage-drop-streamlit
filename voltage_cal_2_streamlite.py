import streamlit as st
import math
import cmath

# ---------------- Aluminium cable defaults (per km) ----------------

AL_CABLE_TABLE = {
    "Al 50 sq.mm":  {"R": 0.641, "X": 0.083, "C": 0.20e-6},
    "Al 95 sq.mm":  {"R": 0.320, "X": 0.080, "C": 0.25e-6},
    "Al 120 sq.mm": {"R": 0.253, "X": 0.080, "C": 0.30e-6},
    "Al 185 sq.mm": {"R": 0.161, "X": 0.078, "C": 0.35e-6},
}

# ---------------- Core calculation functions ----------------

def distributed_line_voltage_drop(
    V_source,
    I_load,
    length_km,
    R_per_km,
    X_per_km,
    C_per_km,
    freq=50
):
    R = R_per_km
    X = X_per_km
    C = C_per_km
    G = 0.0

    Z = complex(R, X)
    Y = complex(G, 2 * math.pi * freq * C)

    if abs(Y) == 0:
        V_source_mag = abs(V_source)
        Z_total = Z * length_km
        V_drop_simple = abs(I_load) * abs(Z_total)
        V_load_simple = V_source_mag - V_drop_simple
        pct_simple = (V_drop_simple / V_source_mag) * 100 if V_source_mag > 0 else 0
        return {
            "V_load": V_load_simple,
            "I_source": abs(I_load),
            "V_drop": V_drop_simple,
            "percent_drop": pct_simple,
            "gamma": 0,
            "Zc": None
        }

    gamma = cmath.sqrt(Z * Y)
    Zc = cmath.sqrt(Z / Y)

    cosh_gL = cmath.cosh(gamma * length_km)
    sinh_gL = cmath.sinh(gamma * length_km)

    V_load_c = V_source * cosh_gL - I_load * Zc * sinh_gL
    I_source_c = I_load * cosh_gL - (V_source / Zc) * sinh_gL

    V_source_mag = abs(V_source)
    V_load_mag = abs(V_load_c)

    V_drop = V_source_mag - V_load_mag
    pct_drop = (V_drop / V_source_mag) * 100 if V_source_mag > 0 else 0

    return {
        "V_load": V_load_c,
        "I_source": I_source_c,
        "V_drop": V_drop,
        "percent_drop": pct_drop,
        "gamma": gamma,
        "Zc": Zc
    }


def calc_transformer_current(system_type, kVA, Vsec):
    if system_type == "1ph":
        return (kVA * 1000) / Vsec
    elif system_type == "3ph":
        return (kVA * 1000) / (math.sqrt(3) * Vsec)
    else:
        raise ValueError("ระบบไฟฟ้าไม่ถูกต้อง")


def check_overload(I_rated, currents_dict):
    warnings = []
    for phase, I in currents_dict.items():
        if I > I_rated:
            warnings.append(
                f"⚠ WARNING: {phase} current {I:.2f} A exceeds transformer rated {I_rated:.2f} A"
            )
    return warnings


def current_phasor(I, pf, base_angle_deg=0, lagging=True):
    pf = max(min(pf, 1.0), 0.0)
    phi = math.acos(pf)
    if not lagging:
        phi = -phi
    ang = math.radians(base_angle_deg) - phi
    return complex(I * math.cos(ang), I * math.sin(ang))


def calc_neutral_current(Ia_c, Ib_c, Ic_c):
    In = -(Ia_c + Ib_c + Ic_c)
    return abs(In)


def calc_voltage_unbalance_from_magnitudes(Va, Vb, Vc):
    avgV = (Va + Vb + Vc) / 3.0
    if avgV == 0:
        return 0.0
    max_dev = max(abs(Va - avgV), abs(Vb - avgV), abs(Vc - avgV))
    return (max_dev / avgV) * 100.0


# ---------------- Streamlit UI ----------------

st.title("Voltage Drop Calculator (Distributed Line Model)")
st.caption("by ผปร.กวว.ฉ.2 version beta 1.0.0")

system_type = st.selectbox("ระบบไฟฟ้า", ["1ph", "3ph"])

kVA = st.number_input("หม้อแปลง (kVA)", value=50.0)
Vsec = st.number_input("แรงดันทุติยภูมิ (Vsec)", value=400.0)

cable_type = st.selectbox("ชนิดสาย Al", list(AL_CABLE_TABLE.keys()))
length_m = st.number_input("ความยาวสาย (m)", value=100.0)

R_per_km = AL_CABLE_TABLE[cable_type]["R"]
X_per_km = AL_CABLE_TABLE[cable_type]["X"]
C_per_km = AL_CABLE_TABLE[cable_type]["C"]

st.write(f"**R = {R_per_km} Ω/km**, **X = {X_per_km} Ω/km**, **C = {C_per_km:.2e} F/km**")

length_km = length_m / 1000.0

I_rated = calc_transformer_current(system_type, kVA, Vsec)
st.info(f"Transformer rated current: **{I_rated:.2f} A**")

# ---------------- 1 Phase ----------------

if system_type == "1ph":
    Vs = st.number_input("แรงดันเฟส (V)", value=230.0)
    I = st.number_input("กระแสโหลด (A)", value=50.0)
    pf = st.number_input("Power Factor", value=0.85)

    if st.button("คำนวณ"):
        I_load_c = current_phasor(I, pf, base_angle_deg=0, lagging=True)

        res = distributed_line_voltage_drop(
            V_source=complex(Vs, 0),
            I_load=I_load_c,
            length_km=length_km,
            R_per_km=R_per_km,
            X_per_km=X_per_km,
            C_per_km=C_per_km,
            freq=50
        )

        st.subheader("ผลลัพธ์ระบบ 1 เฟส")
        st.write(f"แรงดันต้นทาง: {Vs:.2f} V")
        st.write(f"แรงดันปลายสาย: {abs(res['V_load']):.2f} V")
        st.write(f"แรงดันตกคร่อม: {res['V_drop']:.2f} V")
        st.write(f"%VD: {res['percent_drop']:.2f} %")

        warnings = check_overload(I_rated, {"1-phase": abs(I_load_c)})
        for w in warnings:
            st.error(w)

# ---------------- 3 Phase ----------------

else:
    Va = st.number_input("แรงดันเฟส A (V)", value=230.0)
    Vb = st.number_input("แรงดันเฟส B (V)", value=230.0)
    Vc = st.number_input("แรงดันเฟส C (V)", value=230.0)

    Ia = st.number_input("กระแสเฟส A (A)", value=80.0)
    Ib = st.number_input("กระแสเฟส B (A)", value=75.0)
    Ic = st.number_input("กระแสเฟส C (A)", value=70.0)

    pfA = st.number_input("PF เฟส A", value=0.85)
    pfB = st.number_input("PF เฟส B", value=0.90)
    pfC = st.number_input("PF เฟส C", value=0.88)

    if st.button("คำนวณ"):
        Va_c = cmath.rect(Va, math.radians(0))
        Vb_c = cmath.rect(Vb, math.radians(-120))
        Vc_c = cmath.rect(Vc, math.radians(120))

        Ia_c = current_phasor(Ia, pfA, base_angle_deg=0)
        Ib_c = current_phasor(Ib, pfB, base_angle_deg=-120)
        Ic_c = current_phasor(Ic, pfC, base_angle_deg=120)

        resA = distributed_line_voltage_drop(Va_c, Ia_c, length_km, R_per_km, X_per_km, C_per_km)
        resB = distributed_line_voltage_drop(Vb_c, Ib_c, length_km, R_per_km, X_per_km, C_per_km)
        resC = distributed_line_voltage_drop(Vc_c, Ic_c, length_km, R_per_km, X_per_km, C_per_km)

        VA_load = abs(resA["V_load"])
        VB_load = abs(resB["V_load"])
        VC_load = abs(resC["V_load"])

        Vunb = calc_voltage_unbalance_from_magnitudes(VA_load, VB_load, VC_load)
        In = calc_neutral_current(Ia_c, Ib_c, Ic_c)

        st.subheader("ผลลัพธ์ระบบ 3 เฟส")

        st.write("### Phase A")
        st.write(f"Vload: {VA_load:.2f} V")
        st.write(f"Vdrop: {resA['V_drop']:.2f} V")
        st.write(f"%VD: {resA['percent_drop']:.2f} %")

        st.write("### Phase B")
        st.write(f"Vload: {VB_load:.2f} V")
        st.write(f"Vdrop: {resB['V_drop']:.2f} V")
        st.write(f"%VD: {resB['percent_drop']:.2f} %")

        st.write("### Phase C")
        st.write(f"Vload: {VC_load:.2f} V")
        st.write(f"Vdrop: {resC['V_drop']:.2f} V")
        st.write(f"%VD: {resC['percent_drop']:.2f} %")

        st.write(f"Neutral current: {In:.2f} A")
        st.write(f"Voltage unbalance: {Vunb:.2f} %")

        warnings = check_overload(I_rated, {
            "Phase A": abs(Ia_c),
            "Phase B": abs(Ib_c),
            "Phase C": abs(Ic_c)
        })
        for w in warnings:
            st.error(w)
