from otree.api import *
import csv
import random
from pathlib import Path

import otree.constants

# El botón «Advance slowest participants» del Monitor avanza a todos los
# participantes de la sala con un solo clic (oTree lo limita a 20 por defecto).
otree.constants.ADVANCE_SLOWEST_BATCH_SIZE = 60

doc = """
El margen de la derrota y la decisión de volver a competir.

Secuencia: ronda 1 por pieza, elección inicial (pieza o torneo), lotería de
Eckel y Grossman, torneo obligatorio contra un rival del piloto, asignación por
bloques de la condición informativa (T0 solo resultado, T1 resultado y margen),
elección para la ronda 3 (variable dependiente), creencia sobre el cuartil,
atribución, ronda 3, cuestionario y pago de una decisión sorteada.

Las pantallas de espera no avanzan solas: el investigador da la orden desde la
pestaña Monitor con el botón «Advance slowest participants».
"""


class C(BaseConstants):
    NAME_IN_URL = 'margen'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 1
    # Loterías de Eckel y Grossman (2008), escaladas a un máximo de 3 dólares.
    LOTERIAS = [
        (1.20, 1.20),
        (1.00, 1.60),
        (0.85, 1.90),
        (0.70, 2.20),
        (0.50, 2.60),
        (0.10, 3.00),
    ]
    ARCHIVO_PILOTO = Path(__file__).parent / 'piloto.csv'
    TEXTO_RIVAL = (
        'una persona que participó en una sesión anterior de este estudio, '
        'elegida al azar según una regla fija'
    )


# ---------------------------------------------------------------------------
# Datos del piloto y emparejamiento
# ---------------------------------------------------------------------------

_cache_piloto = {}


def leer_piloto():
    """Devuelve una lista de pares (puntaje ronda 1, puntaje torneo) del piloto."""
    if 'filas' not in _cache_piloto:
        filas = []
        with open(C.ARCHIVO_PILOTO, newline='', encoding='utf-8-sig') as f:
            for fila in csv.DictReader(f):
                try:
                    filas.append((int(fila['r1']), int(fila['torneo'])))
                except (KeyError, ValueError):
                    continue
        _cache_piloto['filas'] = filas
    return _cache_piloto['filas']


def pool_rivales(player):
    """En el estudio principal el rival sale del piloto. En el piloto, de la misma sesión."""
    if player.session.config['piloto']:
        return [
            (p.s1, p.s2)
            for p in player.subsession.get_players()
            if p.id_in_subsession != player.id_in_subsession
        ]
    return leer_piloto()


def candidatos(player):
    """Rivales con puntaje de ronda 1 dentro de la ventana. Si hay menos que
    min_rivales, la ventana se amplía solo para este puntaje (sección 3.3)."""
    pool = pool_rivales(player)
    v = player.session.config['ventana']
    minimo = min(player.session.config['min_rivales'], len(pool))
    while True:
        c = [p for p in pool if abs(p[0] - player.s1) <= v]
        if len(c) >= minimo or v > 40:
            return c, v
        v += 1


def cortes_cuartiles(player):
    puntajes = sorted(t for _, t in pool_rivales(player)) or [0]
    n = len(puntajes)
    return [puntajes[int(q * (n - 1))] for q in (0.25, 0.5, 0.75)]


def supera(propio, rival):
    """Gana si tiene más sumas; si empatan, decide un sorteo."""
    if propio != rival:
        return propio > rival, False
    return random.random() < 0.5, True


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


def escala_1_5(label):
    return models.IntegerField(
        label=label,
        choices=[1, 2, 3, 4, 5],
        widget=widgets.RadioSelectHorizontal,
    )


class Player(BasePlayer):
    # Registro
    consentimiento = models.BooleanField(
        label='Confirmo que firmé el consentimiento informado y acepto participar.',
        widget=widgets.CheckboxInput,
        blank=True,
    )
    sexo = models.StringField(
        label='Indique su sexo',
        choices=['Mujer', 'Hombre', 'Prefiero no responder'],
        widget=widgets.RadioSelect,
    )

    # Preguntas de comprensión
    comp_r1 = models.IntegerField(
        label='Si resuelve 6 sumas correctamente y se sortea esta ronda, ¿cuánto recibe por ella?',
        choices=[[1, '$1,50'], [2, '$3,00'], [3, '$6,00']],
        widget=widgets.RadioSelect,
    )
    comp_inicial = models.IntegerField(
        label='Si elige el torneo, resolvió 6 sumas y la otra persona resolvió 5, ¿cuánto recibe?',
        choices=[[1, '$0'], [2, '$3,00'], [3, '$6,00']],
        widget=widgets.RadioSelect,
    )
    comp_torneo = models.IntegerField(
        label='Si resuelve 9 sumas y la otra persona resolvió 10, ¿cuánto recibe por esta ronda?',
        choices=[[1, '$0'], [2, '$4,50'], [3, '$9,00']],
        widget=widgets.RadioSelect,
    )
    errores_comprension = models.IntegerField(initial=0)

    # Tarea de sumas
    s1 = models.IntegerField(initial=0, doc='Sumas correctas en la ronda 1')
    s2 = models.IntegerField(initial=0, doc='Sumas correctas en el torneo')
    s3 = models.IntegerField(initial=0, doc='Sumas correctas en la ronda 3')
    intentos1 = models.IntegerField(initial=0)
    intentos2 = models.IntegerField(initial=0)
    intentos3 = models.IntegerField(initial=0)
    problema = models.StringField(blank=True)
    solucion = models.IntegerField(blank=True)

    # Medidas previas al tratamiento
    eleccion_inicial = models.StringField(
        label='¿Cómo prefiere que se pague su puntaje de la ronda 1 si se sortea esta decisión?',
        choices=[
            ['pieza', 'Pago por pieza: $0,50 por cada suma correcta.'],
            ['torneo', 'Torneo: $1 por suma correcta si su puntaje es mayor que el de la otra persona; si no, $0.'],
        ],
        widget=widgets.RadioSelect,
    )
    loteria = models.IntegerField(
        label='Elija una lotería',
        choices=[
            [k + 1, f'Lotería {k + 1}: ${a:.2f} si sale cara o ${b:.2f} si sale sello'.replace('.', ',')]
            for k, (a, b) in enumerate(C.LOTERIAS)
        ],
        widget=widgets.RadioSelect,
    )

    # Emparejamiento y resultado del torneo
    ventana_usada = models.IntegerField(doc='Ventana efectiva tras ampliarla si había menos de min_rivales')
    n_candidatos = models.IntegerField()
    rival_inicial = models.IntegerField(doc='Puntaje de ronda 1 del rival de la elección inicial')
    rival_torneo = models.IntegerField(doc='Puntaje en el torneo del rival sorteado')
    rival_r3 = models.IntegerField(doc='Puntaje en el torneo del rival de la ronda 3')
    margen = models.IntegerField(doc='Puntaje del rival menos puntaje propio en el torneo')
    gano = models.BooleanField()
    empate = models.BooleanField()
    tipo = models.StringField(doc='gana, empate, estrecha o amplia')
    bloque = models.StringField(doc='Bloque de aleatorización (sexo y tipo de resultado)')
    tratamiento = models.IntegerField(doc='0 = T0 solo resultado; 1 = T1 resultado y margen')

    # Variable dependiente y secundarias
    eleccion_r3 = models.StringField(
        label='¿Cómo quiere que se le pague la ronda 3?',
        choices=[
            ['pieza', 'Pago por pieza: $0,50 por cada suma correcta.'],
            ['torneo', 'Torneo: $1 por suma correcta si su puntaje es mayor que el de una nueva persona de una sesión anterior, elegida con la misma regla; si no, $0.'],
        ],
        widget=widgets.RadioSelect,
    )
    creencia = models.IntegerField(
        label='¿En qué grupo cree que se ubicó su puntaje del torneo?',
        choices=[
            [1, 'Grupo 1: entre los puntajes más bajos'],
            [2, 'Grupo 2: un poco por debajo de la mitad'],
            [3, 'Grupo 3: un poco por encima de la mitad'],
            [4, 'Grupo 4: entre los puntajes más altos'],
        ],
        widget=widgets.RadioSelect,
    )
    cuartil_real = models.IntegerField()
    atrib_habilidad = escala_1_5(
        '¿En qué medida cree que el resultado del torneo se debió a su habilidad para sumar? (1 = nada, 5 = totalmente)'
    )
    atrib_suerte = escala_1_5(
        '¿En qué medida cree que el resultado del torneo se debió a la suerte? (1 = nada, 5 = totalmente)'
    )

    # Cuestionario
    edad = models.IntegerField(label='Edad', min=16, max=80)
    carrera = models.StringField(label='Carrera')
    semestre = models.IntegerField(label='Semestre', min=1, max=14)
    margen_recordado = models.StringField(
        label='¿Qué recuerda sobre el resultado del torneo?',
        choices=[
            ['gane', 'Gané'],
            ['perdi', 'Perdí'],
            ['empate', 'Empatamos'],
            ['no', 'No vi esa información o no la recuerdo'],
        ],
        widget=widgets.RadioSelect,
    )
    margen_recordado_num = models.IntegerField(
        label='Si vio la diferencia, ¿por cuántas sumas? (déjelo en blanco si no la vio)',
        blank=True,
        min=0,
        max=50,
    )

    # Pagos
    pago_r1 = models.CurrencyField()
    pago_inicial = models.CurrencyField()
    pago_torneo = models.CurrencyField()
    pago_r3 = models.CurrencyField()
    decision_pagada = models.StringField()
    pago_decision = models.CurrencyField()
    moneda = models.StringField()
    pago_loteria = models.CurrencyField()
    pago_creencia = models.CurrencyField()


# ---------------------------------------------------------------------------
# Tarea de sumas (página en vivo)
# ---------------------------------------------------------------------------


def nuevo_problema(player):
    cfg = player.session.config
    numeros = [random.randint(cfg['numero_minimo'], cfg['numero_maximo']) for _ in range(5)]
    player.problema = ' + '.join(str(n) for n in numeros)
    player.solucion = sum(numeros)


def tarea(player, data, campo, intentos):
    if data.get('tipo') == 'respuesta':
        try:
            r = int(data.get('valor'))
        except (TypeError, ValueError):
            r = None
        setattr(player, intentos, getattr(player, intentos) + 1)
        if r is not None and r == player.solucion:
            setattr(player, campo, getattr(player, campo) + 1)
        nuevo_problema(player)
    elif not player.field_maybe_none('problema'):
        nuevo_problema(player)
    return {
        player.id_in_group: dict(
            problema=player.problema, correctas=getattr(player, campo)
        )
    }


def live_r1(player, data):
    return tarea(player, data, 's1', 'intentos1')


def live_torneo(player, data):
    return tarea(player, data, 's2', 'intentos2')


def live_r3(player, data):
    return tarea(player, data, 's3', 'intentos3')


# ---------------------------------------------------------------------------
# Resultados del torneo y asignación por bloques
# ---------------------------------------------------------------------------


def resultados_torneo(group):
    corte = group.session.config['corte_estrecha']
    players = group.get_players()
    for p in players:
        c, v = candidatos(p)
        if not c:
            c = [(p.s1, p.s2)]
        p.ventana_usada = v
        p.n_candidatos = len(c)
        rival = random.choice(c)
        p.rival_torneo = rival[1]
        p.rival_inicial = random.choice(c)[0]
        otros = [x for x in c if x is not rival] or c
        p.rival_r3 = random.choice(otros)[1]
        p.margen = p.rival_torneo - p.s2
        p.gano, p.empate = supera(p.s2, p.rival_torneo)
        if p.gano:
            p.tipo = 'empate' if p.empate else 'gana'
        elif p.empate:
            p.tipo = 'empate'
        else:
            p.tipo = 'estrecha' if p.margen <= corte else 'amplia'
        cortes = cortes_cuartiles(p)
        p.cuartil_real = 1 + sum(1 for x in cortes if p.s2 > x)

    # Aleatorización en bloques (sección 3.4). La sesión ya es un bloque.
    # Perdedores: sexo x tipo de derrota. Ganadores y empates: sexo.
    bloques = {}
    for p in players:
        grupo = p.tipo if p.tipo in ('estrecha', 'amplia') else 'gana_o_empata'
        p.bloque = f"{p.field_maybe_none('sexo') or 'Sin dato'} | {grupo}"
        bloques.setdefault(p.bloque, []).append(p)
    for miembros in bloques.values():
        random.shuffle(miembros)
        mitad = len(miembros) // 2
        for i, p in enumerate(miembros):
            if i < 2 * mitad:
                p.tratamiento = 1 if i < mitad else 0
            else:
                p.tratamiento = random.randint(0, 1)  # último de un bloque impar


def lineas_resultado(player):
    s = lambda n: 'suma' if abs(n) == 1 else 'sumas'
    lineas = [
        'Ganó esta ronda.' if player.gano else 'No ganó esta ronda.',
        f'Usted resolvió {player.s2} {s(player.s2)} correctamente.',
    ]
    if player.tratamiento == 1:
        d = abs(player.margen)
        if d == 0:
            quien = 'le favoreció a usted' if player.gano else 'favoreció a su rival'
            lineas.append(f'Su rival resolvió {player.rival_torneo}. Empataron y el sorteo {quien}.')
        else:
            verbo = 'ganó' if player.gano else 'perdió'
            lineas.append(f'Su rival resolvió {player.rival_torneo}. Usted {verbo} por {d} {s(d)}.')
    return lineas


# ---------------------------------------------------------------------------
# Pagos
# ---------------------------------------------------------------------------


def calcular_pagos(group):
    cfg = group.session.config
    pieza, torneo = cfg['pago_pieza'], cfg['pago_torneo']
    for p in group.get_players():
        if p.field_maybe_none('rival_torneo') is None:
            continue
        p.pago_r1 = cu(pieza * p.s1)
        if (p.field_maybe_none('eleccion_inicial') or 'pieza') == 'pieza':
            p.pago_inicial = cu(pieza * p.s1)
        else:
            gana, _ = supera(p.s1, p.rival_inicial)
            p.pago_inicial = cu(torneo * p.s1 if gana else 0)
        p.pago_torneo = cu(torneo * p.s2 if p.gano else 0)
        if (p.field_maybe_none('eleccion_r3') or 'pieza') == 'pieza':
            p.pago_r3 = cu(pieza * p.s3)
        else:
            gana, _ = supera(p.s3, p.rival_r3)
            p.pago_r3 = cu(torneo * p.s3 if gana else 0)

        opciones = [
            ('Ronda 1', p.pago_r1),
            ('Elección inicial', p.pago_inicial),
            ('Torneo', p.pago_torneo),
            ('Ronda 3', p.pago_r3),
        ]
        p.decision_pagada, p.pago_decision = random.choice(opciones)
        p.moneda = random.choice(['cara', 'sello'])
        a, b = C.LOTERIAS[(p.field_maybe_none('loteria') or 1) - 1]
        p.pago_loteria = cu(a if p.moneda == 'cara' else b)
        p.pago_creencia = cu(cfg['pago_creencia'] if p.field_maybe_none('creencia') == p.cuartil_real else 0)
        p.payoff = p.pago_decision + p.pago_loteria + p.pago_creencia


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------


def tiempo_ronda(player):
    return player.session.config['duracion_ronda']


def cubiculo(player):
    label = player.participant.label
    if label:
        digitos = ''.join(ch for ch in label if ch.isdigit())
        return 'Cubículo ' + (digitos.zfill(2) if digitos else label)
    return 'Cubículo ' + str(player.id_in_subsession).zfill(2)


def comprension(campo, correcta, mensaje):
    def error_message(player, values):
        if values[campo] != correcta:
            player.errores_comprension += 1
            return mensaje
    return error_message


class Pantalla(Page):
    """Página con el diseño del anexo: barra negra superior y tarjeta con borde."""
    use_blank_layout = True
    etapa = ''

    @classmethod
    def vars_for_template(cls, player):
        d = dict(cub=cubiculo(player), etapa=cls.etapa)
        d.update(cls.extra(player))
        return d

    @staticmethod
    def extra(player):
        return {}


def espera(nombre, titulo, texto, etapa):
    """Pantalla de espera que NO avanza sola: el investigador da la orden desde
    el Monitor con el botón «Advance slowest participants»."""
    class Espera(Pantalla):
        template_name = 'margen/Espera.html'

        @staticmethod
        def extra(player):
            return dict(titulo=titulo, texto=texto)

    Espera.etapa = etapa
    Espera.__name__ = nombre
    Espera.__qualname__ = nombre
    return Espera


class Calculo(WaitPage):
    """Espera técnica de un instante mientras el programa calcula."""
    template_name = 'margen/Calculo.html'
    texto = ''
    etapa = ''

    @classmethod
    def vars_for_template(cls, player):
        return dict(cub=cubiculo(player), texto=cls.texto, etapa=cls.etapa)


class Bienvenida(Pantalla):
    etapa = 'Registro e instrucciones generales'
    form_model = 'player'
    form_fields = ['consentimiento', 'sexo']

    @staticmethod
    def error_message(player, values):
        if not values['consentimiento']:
            return 'Para continuar debe confirmar que firmó el consentimiento informado.'


class InstruccionesGenerales(Pantalla):
    etapa = 'Registro e instrucciones generales'

    @staticmethod
    def extra(player):
        s = tiempo_ronda(player)
        if s % 60 == 0:
            m = s // 60
            return dict(duracion='1 minuto' if m == 1 else f'{m} minutos')
        return dict(duracion=f'{s} segundos')


EsperaInicio = espera(
    'EsperaInicio', 'Por favor, espere',
    'La sesión continuará cuando quien dirige el experimento lo indique.',
    'Registro e instrucciones generales')


class InstruccionesR1(Pantalla):
    etapa = 'Ronda 1: instrucciones'
    form_model = 'player'
    form_fields = ['comp_r1']
    error_message = staticmethod(comprension(
        'comp_r1', 2, 'Respuesta incorrecta. Cada suma correcta paga $0,50. Inténtelo de nuevo.'))


EsperaR1 = espera(
    'EsperaR1', 'Por favor, espere',
    'La ronda 1 comenzará cuando todos estén listos.',
    'Ronda 1: instrucciones')


class TareaR1(Pantalla):
    etapa = 'Ronda 1: sumas'
    template_name = 'margen/Tarea.html'
    live_method = staticmethod(live_r1)
    get_timeout_seconds = staticmethod(tiempo_ronda)

    @staticmethod
    def extra(player):
        return dict(titulo='Ronda 1', regla='Pago por pieza: $0,50 por cada suma correcta.')


EsperaPostR1 = espera(
    'EsperaPostR1', 'Por favor, espere',
    'Espere a que los demás participantes terminen.',
    'Ronda 1: sumas')


class EleccionInicial(Pantalla):
    etapa = 'Elección inicial y lotería'
    form_model = 'player'
    form_fields = ['eleccion_inicial', 'comp_inicial']
    error_message = staticmethod(comprension(
        'comp_inicial', 3,
        'Respuesta incorrecta en la pregunta de comprensión. Si su puntaje es mayor, recibe $1 por cada suma correcta.'))

    @staticmethod
    def extra(player):
        return dict(rival=C.TEXTO_RIVAL)


class Loteria(Pantalla):
    etapa = 'Elección inicial y lotería'
    form_model = 'player'
    form_fields = ['loteria']

    @staticmethod
    def extra(player):
        filas = [
            dict(n=k + 1, cara=f'${a:.2f}'.replace('.', ','), sello=f'${b:.2f}'.replace('.', ','))
            for k, (a, b) in enumerate(C.LOTERIAS)
        ]
        return dict(filas=filas)


EsperaTorneo = espera(
    'EsperaTorneo', 'Por favor, espere',
    'La sesión continuará cuando quien dirige el experimento lo indique.',
    'Elección inicial y lotería')


class InstruccionesTorneo(Pantalla):
    etapa = 'Torneo: instrucciones'
    form_model = 'player'
    form_fields = ['comp_torneo']
    error_message = staticmethod(comprension(
        'comp_torneo', 1, 'Respuesta incorrecta. Solo recibe pago si su puntaje es mayor. Inténtelo de nuevo.'))

    @staticmethod
    def extra(player):
        return dict(rival=C.TEXTO_RIVAL)


EsperaTorneoInicio = espera(
    'EsperaTorneoInicio', 'Por favor, espere',
    'El torneo comenzará cuando todos estén listos.',
    'Torneo: instrucciones')


class TareaTorneo(Pantalla):
    etapa = 'Torneo: sumas'
    template_name = 'margen/Tarea.html'
    live_method = staticmethod(live_torneo)
    get_timeout_seconds = staticmethod(tiempo_ronda)

    @staticmethod
    def extra(player):
        return dict(titulo='Ronda 2: torneo',
                    regla='Torneo: $1 por cada suma correcta si supera a la otra persona.')


EsperaResultados = espera(
    'EsperaResultados', 'Por favor, espere',
    'Se están calculando los resultados del torneo.',
    'Torneo: sumas')


class CalculoResultados(Calculo):
    after_all_players_arrive = resultados_torneo
    texto = 'Se están calculando los resultados del torneo.'
    etapa = 'Torneo: sumas'


class Resultado(Pantalla):
    etapa = 'Resultados del torneo'

    @staticmethod
    def extra(player):
        return dict(lineas=lineas_resultado(player))


class EleccionR3(Pantalla):
    etapa = 'Elección para la ronda 3 y creencia'
    form_model = 'player'
    form_fields = ['eleccion_r3']


class Creencias(Pantalla):
    etapa = 'Elección para la ronda 3 y creencia'
    form_model = 'player'
    form_fields = ['creencia', 'atrib_habilidad', 'atrib_suerte']

    @staticmethod
    def extra(player):
        if player.session.config['piloto']:
            personas = 'las personas de esta sesión'
        else:
            personas = 'las personas que participaron antes en este estudio'
        return dict(personas=personas)


EsperaR3 = espera(
    'EsperaR3', 'Por favor, espere',
    'La ronda 3 comenzará cuando todos estén listos.',
    'Elección para la ronda 3 y creencia')


class TareaR3(Pantalla):
    etapa = 'Ronda 3: sumas'
    template_name = 'margen/Tarea.html'
    live_method = staticmethod(live_r3)
    get_timeout_seconds = staticmethod(tiempo_ronda)

    @staticmethod
    def extra(player):
        if player.field_maybe_none('eleccion_r3') == 'torneo':
            regla = 'Torneo: $1 por cada suma correcta si supera a la otra persona.'
        else:
            regla = 'Pago por pieza: $0,50 por cada suma correcta.'
        return dict(titulo='Ronda 3', regla=regla)


class Cuestionario(Pantalla):
    etapa = 'Cuestionario final'
    form_model = 'player'
    form_fields = ['edad', 'carrera', 'semestre', 'margen_recordado', 'margen_recordado_num']


EsperaPago = espera(
    'EsperaPago', 'Por favor, espere',
    'Se está calculando su pago.',
    'Cuestionario final')


class CalculoPagos(Calculo):
    after_all_players_arrive = calcular_pagos
    texto = 'Se está calculando su pago.'
    etapa = 'Cuestionario final'


class Pago(Pantalla):
    etapa = 'Pago'

    @staticmethod
    def extra(player):
        if player.field_maybe_none('decision_pagada') is None:
            return dict(listo=False)
        return dict(
            listo=True,
            asistencia=player.session.config['participation_fee'],
            total=player.participant.payoff_plus_participation_fee(),
        )


page_sequence = [
    Bienvenida,
    InstruccionesGenerales,
    EsperaInicio,
    InstruccionesR1,
    EsperaR1,
    TareaR1,
    EsperaPostR1,
    EleccionInicial,
    Loteria,
    EsperaTorneo,
    InstruccionesTorneo,
    EsperaTorneoInicio,
    TareaTorneo,
    EsperaResultados,
    CalculoResultados,
    Resultado,
    EleccionR3,
    Creencias,
    EsperaR3,
    TareaR3,
    Cuestionario,
    EsperaPago,
    CalculoPagos,
    Pago,
]


# ---------------------------------------------------------------------------
# Panel del investigador y exportación de datos
# ---------------------------------------------------------------------------


def vars_for_admin_report(subsession):
    players = subsession.get_players()
    filas = []
    for p in players:
        filas.append(dict(
            id=p.participant.label or p.participant.code,
            sexo=p.field_maybe_none('sexo') or '',
            s1=p.s1, s2=p.s2,
            rival='' if p.field_maybe_none('rival_torneo') is None else p.rival_torneo,
            margen='' if p.field_maybe_none('margen') is None else p.margen,
            tipo=p.field_maybe_none('tipo') or '',
            t={0: 'T0', 1: 'T1'}.get(p.field_maybe_none('tratamiento'), ''),
            r3=p.field_maybe_none('eleccion_r3') or '',
            total=p.participant.payoff_plus_participation_fee(),
        ))
    asignados = [p for p in players if p.field_maybe_none('tratamiento') is not None]
    resumen = {}
    for p in asignados:
        resumen.setdefault(p.bloque, [0, 0])[p.tratamiento] += 1
    pagos = [p.participant.payoff_plus_participation_fee() for p in players]

    pool = leer_piloto()
    v = subsession.session.config['ventana']
    puntajes = sorted({a for a, _ in pool})
    pocos = [s for s in puntajes if sum(1 for a, _ in pool if abs(a - s) <= v) < 5]
    return dict(
        filas=filas,
        bloques=[dict(bloque=k, t0=x[0], t1=x[1]) for k, x in sorted(resumen.items())],
        total_pagos=sum(pagos) if pagos else cu(0),
        n=len(players),
        n_piloto=len(pool),
        modo_piloto=subsession.session.config['piloto'],
        pocos=', '.join(str(s) for s in pocos) or 'ninguno',
        ventana=v,
    )


def custom_export(players):
    campos = [
        'sexo', 's1', 'eleccion_inicial', 'loteria', 's2', 'rival_torneo', 'margen',
        'gano', 'empate', 'tipo', 'bloque', 'tratamiento', 'ventana_usada', 'n_candidatos',
        'eleccion_r3', 'creencia', 'cuartil_real', 'atrib_habilidad', 'atrib_suerte',
        's3', 'edad', 'carrera', 'semestre', 'margen_recordado', 'margen_recordado_num',
        'errores_comprension', 'decision_pagada', 'pago_decision', 'pago_loteria', 'pago_creencia',
    ]
    yield ['sesion', 'participante', 'etiqueta', 'piloto'] + campos + ['volver_a_competir']
    for p in players:
        fila = [p.session.code, p.participant.code, p.participant.label or '', int(p.session.config['piloto'])]
        fila += [p.field_maybe_none(c) for c in campos]
        r3 = p.field_maybe_none('eleccion_r3')
        fila.append('' if r3 is None else int(r3 == 'torneo'))
        yield fila
