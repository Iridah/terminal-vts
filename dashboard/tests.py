from datetime import date
from decimal import Decimal
from django.test import TestCase
from .models import Colaborador
from .eremita_engine import EremitaEngine
from .akama import AkamaStrategy


def crear_colaborador(**kw):
    datos = dict(rut='111111111', apellido_paterno='Prueba', apellido_materno='Dummy',
                 nombres='Trabajador', cargo='Gerente', tipo_contrato='INDEFINIDO',
                 fecha_inicio=date(2025, 11, 1), sueldo_base=Decimal('539000'))
    datos.update(kw)
    return Colaborador.objects.create(**datos)


class RutTests(TestCase):
    def test_normaliza_con_puntos_y_guion(self):
        self.assertEqual(AkamaStrategy.normalizar_rut('11.111.111-1'), '111111111')


class LiquidacionTests(TestCase):
    def test_liquidacion_basica_fonasa(self):
        c = crear_colaborador()
        r = EremitaEngine.calcular_liquidacion(c, Decimal('39000'))
        self.assertEqual(r['siete_legal'], Decimal('37730'))
        self.assertEqual(r['liquido'], r['ti'] - r['total_descuentos'])

    def test_mortaja_no_se_cae(self):
        c = crear_colaborador()
        r = EremitaEngine.calcular_mortaja_provisoria(c)
        self.assertIn('reserva_total', r)


from .provision import calcular_provision, resumen_empresa, anios_indemnizables
from .models import ProvisionDespido


class ProvisionTests(TestCase):
    def test_fraccion_mayor_a_seis_meses_cuenta_como_anio(self):
        self.assertEqual(anios_indemnizables(date(2025, 1, 1), date(2025, 7, 20)), 0)  # 6 m 19 d -> 6 meses
        self.assertEqual(anios_indemnizables(date(2025, 1, 1), date(2025, 8, 2)), 1)   # 7 meses
        self.assertEqual(anios_indemnizables(date(2010, 1, 1), date(2026, 1, 1)), 11)  # tope

    def test_provision_caso_dummy(self):
        c = crear_colaborador(fecha_inicio=date(2025, 11, 1), sueldo_base=Decimal('539000'))
        cfg = ProvisionDespido.actual()
        p = calcular_provision(c, Decimal('39000'), cfg, hoy=date(2026, 11, 26))
        self.assertEqual(p['meses'], 12)
        self.assertEqual(p['anios_indemnizables'], 1)
        self.assertEqual(p['indemnizacion'], Decimal('539000'))
        self.assertEqual(p['aviso'], Decimal('539000'))
        self.assertEqual(p['dias_vacaciones'], Decimal('15.00'))
        self.assertEqual(p['vacaciones'], Decimal('269500'))
        self.assertEqual(p['total'], Decimal('1347500'))

    def test_tope_90_uf(self):
        c = crear_colaborador(sueldo_base=Decimal('5000000'))
        p = calcular_provision(c, Decimal('39000'), ProvisionDespido.actual(), hoy=date(2026, 11, 26))
        self.assertTrue(p['tope_aplicado'])
        self.assertEqual(p['base_topada'], Decimal('3510000'))

    def test_cobertura_semaforo(self):
        cfg = ProvisionDespido.actual()
        filas = [{'total': Decimal('1000000')}]
        cfg.deposito_monto = Decimal('1100000'); self.assertEqual(resumen_empresa(filas, cfg)['estado'], 'ok')
        cfg.deposito_monto = Decimal('1050000'); self.assertEqual(resumen_empresa(filas, cfg)['estado'], 'justo')
        cfg.deposito_monto = Decimal('900000');  self.assertEqual(resumen_empresa(filas, cfg)['estado'], 'bajo')
