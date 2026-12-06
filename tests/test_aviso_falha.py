from oraculo.domain.aviso_falha import MonitorDeFalhas


def test_primeira_falha_nao_avisa_segunda_sim():
    m = MonitorDeFalhas("t")
    assert m.registrar(True, 1000.0) is None
    ref = m.registrar(True, 1300.0)
    assert ref is not None and ref.startswith("atena:t:")


def test_ciclo_bom_zera_a_contagem():
    m = MonitorDeFalhas("t")
    m.registrar(True, 0.0)
    m.registrar(False, 300.0)
    assert m.registrar(True, 600.0) is None


def test_depois_do_aviso_cala_por_uma_hora_e_volta_depois():
    m = MonitorDeFalhas("t")
    m.registrar(True, 0.0)
    assert m.registrar(True, 300.0) is not None
    assert m.registrar(True, 600.0) is None
    assert m.registrar(True, 300.0 + 3600) is not None
