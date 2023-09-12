from dotenv import load_dotenv
import os
import psycopg2
import requests
import json
from datetime import datetime
from datetime import date
from itertools import groupby
import operator

# this loads environment variables
load_dotenv()


# create a connection to database
def get_db_connection():
    try:
        conn = psycopg2.connect(
            host=os.getenv("dbhost"),
            database=os.getenv("database"),
            user=os.getenv("dbuser"),
            password=os.getenv("dbpassword"),
        )
        conn.autocommit = True
        print("Conectado a bd en host: ", os.getenv("dbhost"))
    except Exception as e:
        print("Error al conectar base de datos: ", e)
    return conn


# generate neccesary token to query layers in portal
def generateToken(url):
    # define  a payload to generate token, token is generated for specific url or referer
    tokenPayload = {
        "username": os.getenv("portalUsername"),
        "password": os.getenv("portalpassword"),
        "client": "referer",
        "referer": url,
        "expiration": 60,
        "f": "json",
    }
    # define headers for post request
    headers = {"Content-Type": "application/x-www-form-urlencoded"}

    response = requests.post(os.getenv("tokenUrl"), data=tokenPayload, headers=headers)
    response.raise_for_status()  # Raise an exception for HTTP errors (4xx and 5xx)
    response = json.loads(response.text)
    return response["token"]


def getFeaturesFromPortal(queryUrl, token, where="1=1"):
    # define payload to query layers in portal
    featureQueryPayload = {
        "where": where,
        "geometryType": "esriGeometryEnvelope",
        "spatialRel": "esriSpatialRelIntersects",
        "units": "esriSRUnit_Meter",
        "outFields": "*",
        "outSR": '{     "wkid": 4326,     "latestWkid": 4326}',
        "returnGeometry": True,
        "returnIdsOnly": False,
        "returnCountOnly": False,
        "returnExtentOnly": False,
        "returnDistinctValues": False,
        "returnZ": False,
        "returnM": False,
        "sqlFormat": "none",
        "f": "json",
        "token": token,
    }

    response = requests.get(queryUrl, params=featureQueryPayload)
    response = json.loads(response.text)
    return response["features"] if response["features"] else []


# funtion to clear all tables from database
def cleanTables(cursor, connection):
    cursor.execute("DELETE FROM act_tipologiaconstruccion;")
    cursor.execute("DELETE FROM act_linderos;")
    cursor.execute("DELETE FROM act_objetoconstruccion;")
    cursor.execute("DELETE FROM act_grupocalificacion;")
    cursor.execute("DELETE FROM act_califconvencional;")
    cursor.execute("DELETE FROM act_califnoconvencion;")
    cursor.execute("DELETE FROM act_unidadconstruccion;")
    cursor.execute("DELETE FROM act_construccion;")
    cursor.execute("DELETE FROM act_terreno;")
    cursor.execute("DELETE FROM act_ofertasmerinm;")
    cursor.execute("DELETE FROM act_contactovisita;")
    cursor.execute("DELETE FROM act_datoslevantamiento;")
    cursor.execute("ALTER SEQUENCE actterrenoid RESTART WITH 1;")
    cursor.execute("ALTER SEQUENCE actconstruccionid RESTART WITH 1;")
    cursor.execute("ALTER SEQUENCE actunidadcontruccionid RESTART WITH 1;")
    cursor.execute("ALTER SEQUENCE actdatoslevantamientoid RESTART WITH 1;")
    cursor.execute("ALTER SEQUENCE actofertasid RESTART WITH 1;")
    cursor.execute("ALTER SEQUENCE actlinderoid RESTART WITH 1;")
    cursor.execute("ALTER SEQUENCE actcontactovisitaid  RESTART WITH 1;")

    connection.commit()

    print("Tablas borradas correctamente, secuencias reiniciadas")


def impactoOfertaInmobiliaria(ofertaFeatures, cur, conn):
    for i in ofertaFeatures:
        item = i["attributes"]
        # create a select statement to get predioid and link the oferta
        selectPredioId = "select actpredioid from public.act_predio where actpredionumpred = '{}'".format(
            item["codigo_terreno"]
        )
        cur.execute(selectPredioId)

        try:
            predio_id = cur.fetchone()[0]

            acttipoofertaid = 2 if item["act_tipo_oferta"] == 1 else 1
            actvalornegociado = (
                item["act_valor_negociado"]
                if item["act_valor_negociado"] != None
                else 0
            )
            actvalorpedido = (
                item["act_valor_pedido"] if item["act_valor_pedido"] != None else 0
            )
            acttiemofeenmer = (
                item["act_tiempo_oferta"]
                if item["act_tiempo_oferta"] != None
                else "No registra"
            )
            actnumconofe = (
                item["act_numero_contacto"]
                if item["act_numero_contacto"] != None
                else "No registra"
            )
            actnombreofe = (
                item["act_nombre_oferente"]
                if item["act_nombre_oferente"] != None
                else "No registra"
            )
            actofertafeccaptura = (
                datetime.fromtimestamp((item["act_fecha_captura_oferta"]) / 1000)
                if item["act_fecha_captura_oferta"] != None
                else datetime.fromtimestamp((item["last_edited_date"]) / 1000)
            )
            actofertasmerinmusucre = (
                item["created_user"] if item["created_user"] != None else ""
            )
            actofertasmerinmfechcre = datetime.fromtimestamp(
                (item["created_date"]) / 1000
            )
            actofertasmerinmipcre = (
                item["created_user"] if item["created_user"] != None else ""
            )
            actofertasmerinmusumod = (
                item["last_edited_user"] if item["last_edited_user"] != None else ""
            )
            actofertasmerinmfechmod = datetime.fromtimestamp(
                (item["last_edited_date"]) / 1000
            )
            actofertasmerinmipmod = (
                item["created_user"] if item["created_user"] != None else ""
            )
            actofertasmerinmusucre = (
                item["last_edited_user"] if item["last_edited_user"] != None else ""
            )

            insertOferta = "INSERT INTO\
                public.act_ofertasmerinm (actpredioid,acttipoofertaid,actvalorpedido,actvalornegociado,actofertafeccaptura,\
                acttiemofeenmer,actnumconofe,actnombreofe,actofertasmerinmipmod,actofertasmerinmfechmod,actofertasmerinmusumod,\
                actofertasmerinmipcre,actofertasmerinmfechcre,actofertasmerinmusucre)\
                VALUES ({},{},{},{},'{}','{}','{}','{}','{}','{}','{}','{}','{}','{}');".format(
                predio_id,
                acttipoofertaid,
                actvalorpedido,
                actvalornegociado,
                actofertafeccaptura,
                acttiemofeenmer,
                actnumconofe,
                actnombreofe,
                actofertasmerinmipmod,
                # actofertasmerinmfechmod,
                datetime.now(),
                actofertasmerinmusumod,
                actofertasmerinmipcre,
                actofertasmerinmfechcre,
                actofertasmerinmusucre,
            )
            try:
                cur.execute(insertOferta)
                conn.commit()
            except Exception as e:
                print(
                    "No se inserto en la tabla act_ofertasmerinm, el registro: {}".format(
                        insertOferta
                    ),
                    e,
                )

        except:
            pass


def impactoTerrenoConstruccion(terrenoFeatures, unidadesAgrupadas, cur, conn):
    t_insert = 0
    ut = 0
    uc = 0

    for i in terrenoFeatures:
        npn = i["attributes"]["codigo"]
        actareaterreno = (
            i["attributes"]["act_area_r"]
            if i["attributes"]["act_area_r"] != None
            and i["attributes"]["act_area_r"] != "null"
            else 0
        )
        actareadigitalterreno = (
            i["attributes"]["SHAPE__Area"]
            if i["attributes"]["SHAPE__Area"] != None
            and i["attributes"]["SHAPE__Area"] != "null"
            else 0
        )
        # actavaluoterreno = i['attributes']['act_area_r'] if i['attributes']['act_area_r'] != None and i['attributes']['act_area_r'] != "null" else 0
        # actley56 = True if i["attributes"]["act_ley56"] == 1 else False
        acttipoviaid = (
            i["attributes"]["clase_via"]
            if i["attributes"]["clase_via"] != None
            and i["attributes"]["clase_via"] != "null"
            else 1
        )
        actestadoviaid = (
            i["attributes"]["estado_vias"]
            if i["attributes"]["estado_vias"] != None
            and i["attributes"]["estado_vias"] > 0
            and i["attributes"]["estado_vias"] != "null"
            else 1
        )
        actinfluenciaviaid = (
            i["attributes"]["influencia_via"]
            if i["attributes"]["influencia_via"] != None
            and i["attributes"]["influencia_via"] != "null"
            and i["attributes"]["influencia_via"] > 0
            else 1
        )
        acttopografiaid = (
            i["attributes"]["codificacion"]
            if i["attributes"]["codificacion"] != None
            and i["attributes"]["codificacion"] != "null"
            else 1
        )
        actdestinacionid = (
            i["attributes"]["act_destinaciones"]
            if i["attributes"]["act_destinaciones"] != None
            and i["attributes"]["act_destinaciones"] != "null"
            else 0
        )
        actterrenoipmod = (
            i["attributes"]["last_edited_user"]
            if i["attributes"]["last_edited_user"] != None
            and i["attributes"]["last_edited_user"] != "null"
            else 1
        )
        actterrenofechmod = datetime.fromtimestamp(
            (i["attributes"]["last_edited_date"]) / 1000
        )
        actterrenousumod = (
            i["attributes"]["last_edited_user"]
            if i["attributes"]["last_edited_user"] != None
            and i["attributes"]["last_edited_user"] != "null"
            else 1
        )
        actterrenoipcre = (
            i["attributes"]["created_user"]
            if i["attributes"]["created_user"] != None
            and i["attributes"]["created_user"] != "null"
            else ""
        )
        actterrenofechcre = datetime.fromtimestamp(
            (i["attributes"]["created_date"]) / 1000
            if i["attributes"]["created_date"] != None
            else 1693858851
        )
        actterrenousucre = (
            i["attributes"]["created_user"]
            if i["attributes"]["created_user"] != None
            and i["attributes"]["created_user"] != "null"
            else ""
        )
        # lindNorte = (
        #     i["attributes"]["lind"]
        #     if i["attributes"]["lind"] != None
        #     else "No registra"
        # )
        # lindSur = (
        #     i["attributes"]["act_lindsur"]
        #     if i["attributes"]["act_lindsur"] != None
        #     else "No registra"
        # )
        # lindOriente = (
        #     i["attributes"]["act_linor"]
        #     if i["attributes"]["act_linor"] != None
        #     else "No registra"
        # )
        # lindOccidente = (
        #     i["attributes"]["act_linocc"]
        #     if i["attributes"]["act_linocc"] != None
        #     else "No registra"
        # )
        # linderos = [lindNorte, lindSur, lindOriente, lindOccidente]
        acttienearearegistra = (
            True if i["attributes"]["tiene_area_registral"] == 1 else False
        )
        actarearegistral = (
            i["attributes"]["act_area_r"]
            if i["attributes"]["act_area_r"] != None
            else 0
        )
        actproccatastralregistralid = (
            1 if i["attributes"]["procedimiento"] == "Actualizacion" else 8
        )
        actobservaciones = (
            i["attributes"]["act_observ"]
            if i["attributes"]["act_observ"] != None
            else "No registra"
        )
        actfechavisitapredial = (
            datetime.fromtimestamp((i["attributes"]["act_fecha_"]) / 1000)
            if i["attributes"]["act_fecha_"] != None
            else datetime.fromtimestamp((i["attributes"]["last_edited_date"]) / 1000)
        )

        tipoidentificacion_id = (
            int(i["attributes"]["tipo_de_documento_reconocedor"])
            if i["attributes"]["tipo_de_documento_reconocedor"] != None
            else 1
        )
        ### lo cambie por  numero documento
        actnumdocreconocedor = (
            i["attributes"]["numero_documento"]
            if i["attributes"]["numero_documento"] != None
            else "No registra"
        )
        actprimernomreconocedor = (
            i["attributes"]["segundo_nombre_reconocedor"]
            if i["attributes"]["segundo_nombre_reconocedor"] != None
            else "No registra"
        )
        actsegnomreconocedor = (
            i["attributes"]["segundo_nombre_reconocedor"]
            if i["attributes"]["segundo_nombre_reconocedor"] != None
            else "No registra"
        )
        actprimerapellrecon = (
            i["attributes"]["primer_apellido_reconocedor"]
            if i["attributes"]["primer_apellido_reconocedor"] != None
            else "No registra"
        )
        actsegapellrecon = (
            i["attributes"]["segundo_apellido_reconocedor"]
            if i["attributes"]["segundo_apellido_reconocedor"] != None
            else "No registra"
        )
        actresultadovisitaid = (
            i["attributes"]["resultado_visita"] + 1
            if i["attributes"]["resultado_visita"] != None
            and i["attributes"]["resultado_visita"] == 0
            else 8
        )  # i['attributes']['resultado_visita'] +1 if  i['attributes']['resultado_visita']!= None else 8
        actotroresultadovisita = (
            i["attributes"]["act_otro_r"]
            if i["attributes"]["act_otro_r"] != None
            else "No registra"
        )
        actsuscribeactacolin = (
            i["attributes"]["acta_de_colindancia"]
            if i["attributes"]["acta_de_colindancia"] != None
            else False
        )
        actsuscribeactacolin = True if actsuscribeactacolin == 1 else False
        actdespojoabandono = (
            i["attributes"]["despojo_o_abandono"]
            if i["attributes"]["acta_de_colindancia"] == True
            or i["attributes"]["acta_de_colindancia"] == False
            else False
        )
        actdespojoabandono = True if actdespojoabandono == "Si" else False
        actestratoid = (
            i["attributes"]["estrato"] if i["attributes"]["estrato"] != None else 7
        )
        actotroestrato = (
            i["attributes"]["otro_estrato_"]
            if i["attributes"]["otro_estrato_"] != None
            else 0
        )
        actrelacionpredioid = (
            i["attributes"]["act_relacion_predio_id"]
            if i["attributes"]["act_relacion_predio_id"] != None
            else 1
        )
        actdomicilionotificaciones = (
            i["attributes"]["act_domici"]
            if i["attributes"]["act_domici"] != None
            else "No registra"
        )
        actprimernombre = (
            i["attributes"]["primer_nombre"]
            if i["attributes"]["primer_nombre"] != None
            else "No registra"
        )
        actsegundonombre = (
            i["attributes"]["segundo_nombre"]
            if i["attributes"]["segundo_nombre"] != None
            else "No registra"
        )
        actprimerapellido = (
            i["attributes"]["primer_apellido"]
            if i["attributes"]["primer_apellido"] != None
            else "No Registra"
        )
        actsegundoapellido = (
            i["attributes"]["segundo_apellido"]
            if i["attributes"]["segundo_apellido"] != None
            else "No Registra"
        )
        actcorreoelectronico = (
            i["attributes"]["act_correo"]
            if i["attributes"]["act_correo"] != None
            else "No registra"
        )
        actcelular = (
            i["attributes"]["act_celula"]
            if i["attributes"]["act_celula"] != None
            else "No registra"
        )
        actnumerodocumento = (
            i["attributes"]["act_num_do"]
            if i["attributes"]["act_num_do"] != None
            else "No registra"
        )
        actautorizanotificaciones = (
            True if i["attributes"]["autoriza_notificaciones"] == 1 else False
        )
        pk_predio = npn[2:5] + npn[9:11] + npn[11:13] + npn[13:15] +npn[15:19] + npn[19:23]
        actterrenogeo = i["geometry"]["rings"]

        for ir in actterrenogeo:
            rings = []
            for ri in ir:
                irr = "{} {}".format(ri[0], ri[1])
                rings.append(irr)
            polygonRings = (
                "MULTIPOLYGON(("
                + str(rings).replace("'", "").replace("[", "(").replace("]", ")")
                + "))"
            )

        selectActPredio = "SELECT actpredioid,actpredionumpred  FROM public.act_predio WHERE actpredionumpred = '{}';".format(
            npn
        )

        cur.execute(selectActPredio)
        register = cur.fetchone()
        predioid = register[0]

        terrenoSelect = "SELECT actterrenoid from public.act_terreno where actpredioid = {};".format(
            predioid
        )
        updateTerreno = "UPDATE public.act_terreno	SET actterrenousumod='{}',actterrenousucre='{}',actterrenoobsrec='{}',\
            actnumeropredial='{}',actinfluenciaviaid={},acttipoviaid={},actmanzanaveredacod={},actareadigitalterreno={},\
            actterrenoipmod='{}',actestadoviaid={},acttopografiaid={},actterrenofechmod='{}',actdestinacionid={},\
            actareaterreno={},actterrenofechcre='{}' WHERE actpredioid={};".format(
            actterrenousumod[:19],
            actterrenousucre[:19],
            actobservaciones,
            npn,
            actinfluenciaviaid,
            acttipoviaid,
            npn[14:17],
            actareadigitalterreno,
            actterrenoipmod[:19],
            actestadoviaid,
            acttopografiaid,
            actterrenofechmod,
            # actley56,
            actdestinacionid,
            actareaterreno,
            actterrenofechcre,
            predioid,
        )
        insertTerreno = "INSERT INTO public.act_terreno (actpredioid,actareaterreno,actareadigitalterreno,\
            actavaluoterreno,actmanzanaveredacod,actnumeropredial,acttipoviaid,actestadoviaid,\
            actinfluenciaviaid,acttopografiaid,actdestinacionid,actterrenoipmod,actterrenofechmod,\
            actterrenousumod,actterrenoipcre,actterrenofechcre,actterrenousucre,actterrenodig,\
            actterrenoobsrec,actterrenoestrec,actterrenoobsestdig,actterrenoestdig,actterrenogeo)\
            VALUES ({},{},{},1,{},'{}',{},{},{},{},{},'{}','{}','{}','{}','{}','{}',False,'{}','f','sin observaciones','f', '{}') returning actterrenoid;".format(
            predioid,
            actareaterreno,
            actareadigitalterreno,
            npn[14:17],
            npn,
            # actley56,
            acttipoviaid,
            actestadoviaid,
            actinfluenciaviaid,
            acttopografiaid,
            actdestinacionid,
            actterrenoipmod[:19],
            # actterrenofechmod,
            datetime.now(),
            actterrenousumod[:19],
            actterrenoipcre,
            actterrenofechcre,
            actterrenousucre[:19],
            actobservaciones,
            polygonRings,
        )

        actpuntocardinalid = 1
        # for index, lin in enumerate(linderos):
        #     actpuntocardinalid = index + 1
        #     insertLinderos = "INSERT INTO public.act_linderos (actpredioid,actpuntocardinalid,actlinderodes,actlinderoipmod,\
        #         actlinderofechmod,actlinderousumod,actlinderoactpredioipcre,actlinderofechcre,actlinderousucre)\
        #         VALUES ({},{},'{}','{}','{}','{}','{}','{}','{}');".format(
        #         predioid,
        #         actpuntocardinalid,
        #         lin,
        #         actterrenoipmod,
        #         # actterrenofechmod,
        #         datetime.now(),
        #         actterrenousumod,
        #         actterrenousucre,
        #         actterrenofechcre,
        #         actterrenousucre,
        #     )

        #     try:
        #          cur.execute(insertLinderos)
        #     except Exception as e:
        #         print("Error en Update a la tabla linderos con la sentencia: , {}".format(
        #                 insertLinderos
        #             ),
        #             e,)

        cur.execute(terrenoSelect)
       
        terrenoUpdates = cur.fetchone() if cur.fetchone() else 0
        # este no funciona

        if terrenoUpdates:
            if len(terrenoUpdates) > 0:
                try:
                    cur.execute(updateTerreno)
                    ut += 1
                except Exception as e:
                    print(
                        "Error en Update a la tabla terreno con la sentencia: , {}".format(
                            updateTerreno
                        ),
                        e,
                    )

        else:
            try:
                cur.execute(insertTerreno)
                t_insert += 1
            except Exception as e:
                print(
                    "Error al impactar la tabla terreno con la sentencia: , {}".format(
                        updateTerreno
                    ),
                    e,
                )

        # print(res)
        insertDatosLevantamiento = "INSERT INTO public.act_datoslevantamiento \
            (actpredioid,acttienearearegistra,actarearegistral,actproccatastralregistralid,actobservaciones,actfechavisitapredial,tipoidentificacion_id,\
            actnumdocreconocedor,actprimernomreconocedor,actsegnomreconocedor,actprimerapellrecon,actsegapellrecon,actresultadovisitaid,actotroresultadovisita,\
            actsuscribeactacolin,actdespojoabandono,actestratoid,actotroestrato,act_datoslevantamientoipmod,act_datoslevantamientofechmod,act_datoslevantamientousumod,\
            act_datoslevantamientoipcre,act_datoslevantamientofechcre,act_datoslevantamientousucre)\
            VALUES ({},{},{},{},'{}','{}',{},'{}','{}','{}','{}','{}',{},'{}',{},{},{},'{}','{}','{}','{}','{}','{}','{}') returning actdatoslevantamientoid;".format(
            predioid,
            acttienearearegistra,
            actarearegistral,
            actproccatastralregistralid,
            actobservaciones[:99],  # HAY QUE MODIFICAR ESTO
            actfechavisitapredial,
            tipoidentificacion_id,
            actnumdocreconocedor,
            actprimernomreconocedor,
            actsegnomreconocedor,
            actprimerapellrecon,
            actsegapellrecon,
            actresultadovisitaid,
            actotroresultadovisita[:99],
            actsuscribeactacolin,
            actdespojoabandono,
            actestratoid,
            actotroestrato,
            actterrenoipmod[:19],  # HAY QUE MODIFICAR ESTO
            # actterrenofechmod,
            datetime.now(),
            actterrenousumod[:19],
            actterrenoipcre[:19],
            actterrenofechcre,
            actterrenousucre[:19],
        )
        try:
            cur.execute(insertDatosLevantamiento)
        except Exception as e:
            print(
                "Error en el Insert a la tabla datos levantamiento con la sentencia: {} ".format(
                    insertDatosLevantamiento
                ),
                e,
            )
        actdatoslevantamientoid = cur.fetchone()[0]

        insertContactoVisita = "INSERT INTO public.act_contactovisita (actautorizanotificaciones,actcorreoelectronico,actcelular,\
            actdomicilionotificaciones,actrelacionpredioid,actsegundoapellido,actprimerapellido,actsegundonombre,actprimernombre,\
            actnumerodocumento,actdatoslevantamientoid,actcontactovisitaipmod,actcontactovisitafechmod,actcontactovisitausumod,\
            actcontactovisitaipcre,actcontactovisitafechcre,actcontactovisitausucre)\
            VALUES ({},'{}','{}','{}',{},'{}','{}','{}','{}','{}',{},'{}','{}','{}','{}','{}','{}');".format(
            actautorizanotificaciones,
            actcorreoelectronico,
            actcelular,
            actdomicilionotificaciones,
            actrelacionpredioid,
            actsegundoapellido,
            actprimerapellido,
            actsegundonombre,
            actprimernombre,
            actnumerodocumento,
            actdatoslevantamientoid,
            actterrenoipmod[:19],
            # actterrenofechmod,
            datetime.now(),
            actterrenousumod[:19],
            actterrenoipcre[:19],
            actterrenofechcre,
            actterrenousucre[:19],
        )
        # print(insertContactoVisita)
        try:
            cur.execute(insertContactoVisita)
        except Exception as e:
            print(
                "Error en el Insert a la tabla ContactoVisita, con la sentencia: {}".format(
                    insertContactoVisita
                ),
                e,
            )

        conn.commit()

        """ aca empieza la logica de las construcciones sahagun"""

        construccionesEnTerreno = createConstruccionesByNpn(npn, unidadesAgrupadas)
        if len(construccionesEnTerreno) > 0:
            numeroConstruccion = 1
            for construccion in construccionesEnTerreno.items():
                """Esto accede al conjunto de unidades que pertenecen a una misma construccion en un predio"""

                actnumeropisos = []
                actnumerosotanos = 0
                actnumeromezani = 0
                actnumerosemisotanos = 0
                actconaltura = 0
                actconobservaciones = "Sin Observaciones"
                actconstruccionusumod = (
                    construccion[1][0]["attributes"]["last_edited_user"] # primera unidad de la construccion
                    if construccion[1][0]["attributes"]["last_edited_user"] != None
                    else ''
                )  
                actanoconstruccion = (
                    construccion[1][0]["attributes"]["act_anio_construccion"] # primera unidad de la construccion
                    if construccion[1][0]["attributes"]["act_anio_construccion"] != None
                    else 1900
                )  
                actavaluoconstruccion = 0
                actareaplanoconstruccion = (
                    construccion[1][0]["attributes"]["SHAPE__Area"] # primera unidad de la construccion
                    if construccion[1][0]["attributes"]["SHAPE__Area"] != None
                    else 999999
                )  

                actconstruccionfechmod = (
                    datetime.fromtimestamp((construccion[1][0]["attributes"]["last_edited_date"]) / 1000)
                    if construccion[1][0]["attributes"]["last_edited_date"] != "null"
                    and construccion[1][0]["attributes"]["last_edited_date"] != None
                    else datetime.now()
                 )  
                actconstruccionipmod = actconstruccionusumod
                actconstruccionusucre = (
                    construccion[1][0]["attributes"]["created_user"] # primera unidad de la construccion
                    if construccion[1][0]["attributes"]["created_user"] != None
                    else ''
                )  
                actconstruccionipcre =   actconstruccionusucre
                actconstruccionfechcre = (
                    datetime.fromtimestamp((construccion[1][0]["attributes"]["created_date"]) / 1000)
                    if construccion[1][0]["attributes"]["created_date"] != "null"
                    and construccion[1][0]["attributes"]["created_date"] != None
                    else datetime.now()
                 )  
                
                act_pkconstruccion =  pk_predio + str(numeroConstruccion)

                actareadigitalconstruccion = actareaplanoconstruccion

                try:
                    actterrenogeo = construccion[1][0]["geometry"]["rings"]
                    for ir in actterrenogeo:
                        rings = []
                        for ri in ir:
                            irr = "{} {}".format(ri[0], ri[1])
                            rings.append(irr)
                        polygonRingsV = (
                            "MULTIPOLYGON(("
                            + str(rings)
                            .replace("'", "")
                            .replace("[", "(")
                            .replace("]", ")")
                            + "))"
                        )
                except Exception as e:
                    print(e)
                    polygonRingsV = "POLYGON((0 0, 0 1, 1 1, 1 0, 0 0))"

                for unidad in construccion[1]:
                    actnumeropisos.append(unidad["attributes"]["act_planta"])
                    planta_tipo = unidad["attributes"]["act_tipo_planta"]
                    actconaltura = actconaltura + unidad["attributes"]["act_altura"]

                    if planta_tipo == 2:  # Sotano has code 2
                        actnumerosotanos += 1
                    elif planta_tipo == 1:  # Mezzanine has code 1
                        actnumeromezani += 1
                    elif planta_tipo == 3:  # Semisotano has code 3
                        actnumerosemisotanos += 1

                actnumeropisos = max(actnumeropisos)

        # for construccion in construccionesTerreno:
        #     # if (npn == v['attributes']['codigo']):

        #    
        #    
        #     actareadigitalconstruccion = (
        #         construccion["attributes"]["SHAPE__Area"]
        #         if construccion["attributes"]["SHAPE__Area"] != "null"
        #         and construccion["attributes"]["SHAPE__Area"] != None
        #         else 0
        #     )

        #     act_pkconstruccion = (
        #         construccion["attributes"]["pk_constru"]
        #         if construccion["attributes"]["pk_constru"] != "null"
        #         and construccion["attributes"]["pk_constru"] != None
        #         else 0
        #     )
        #     
            nul = "null"
            default = 0
            numeroConstruccion +=1

            uc += 1

            insertConstruccion = "INSERT INTO public.act_construccion (actpredioid,actidentificador,actnumeropisos,actnumerosotanos,\
                actnumeromezani,actnumerosemisotanos,actanoconstruccion,actavaluoconstruccion,actareaplanoconstruccion,actareadigitalconstruccion,\
                actconaltura,actconobservaciones,actusuacrea,actconstruccionipmod,actconstruccionfechmod,actconstruccionusumod,actconstruccionipcre,\
                actconstruccionfechcre,actconstruccionusucre,act_pkconstruccion,actconstruccionestdig,actconstrucciondig,actconstruccionobsrec,actconstruccionestrec,\
                actconstruccionobsestdig,actconstrucciongeo)\
                VALUES ({},'{}',{},{},{},{},{},{},{},{},{},'{}',{},'{}','{}','{}','{}','{}','{}','{}','L',False,'Sin Observaciones','F','Sin Observaciones','{}') RETURNING act_pkconstruccion, actpredioid, actconstruccionid;".format(
                predioid,
                nul,
                actnumeropisos,
                actnumerosotanos,
                actnumeromezani,
                actnumerosemisotanos,
                actanoconstruccion,
                actavaluoconstruccion,
                actareaplanoconstruccion,
                actareadigitalconstruccion,
                actconaltura,
                actconobservaciones,
                default,
                actconstruccionipmod[:20],
                # actconstruccionfechmod,
                datetime.now(),
                actconstruccionusumod,
                actconstruccionipcre[:20],
                actconstruccionfechcre,
                actconstruccionusucre,
                act_pkconstruccion,
                polygonRingsV,
            )

            try:
                cur.execute(insertConstruccion)
                id_predio = cur.fetchone()
            except Exception as e:
                print(
                    "Error en el Insert a la tabla Construcción con la sentencia: {}".format(
                        insertConstruccion
                    ), 
                    e
                )

                conn.commit()

            '''Inserta las unidades de la construcción en esta parte'''
            print(id_predio)
            for unidad in construccion[1]:
                impactoUnidadCalificacion(id_predio,unidad, cur,conn)

    print("terreno inserts: {}".format(t_insert))
    print("terreno updates: {}".format(ut))
    print("construcciones con codigo en unidad insert :{}".format(uc))
    return 0


def sumNumericVariables(var1, var2, var3, var4):
    variables = [var1, var2, var3, var4]
    total_sum = 0

    for var in variables:
        if var != "none" and isinstance(var, (int, float)):
            total_sum += var

    return total_sum


def impactoUnidadCalificacion(id_construccion, unidadEnConstruccion, cur, conn):
    control = []
    iuc = 0

    controlCount = 0
   
    pkc = id_construccion[0]
    predio_id = id_construccion[1]
    
    act_predioid = predio_id
    actplantatipoid = (
        unidadEnConstruccion["attributes"]["act_tipo_planta"]
        if unidadEnConstruccion["attributes"]["act_tipo_planta"]
        else 1
    )
    actunidadconsttipoid = (
        unidadEnConstruccion["attributes"]["act_tipo_unidad_construccion"] + 1
        if unidadEnConstruccion["attributes"]["act_tipo_unidad_construccion"] != None
        else None
    )
    acttipoconstruccionid = (
        2 if unidadEnConstruccion["attributes"]["act_tipo_construccion"] == 1 else 1
    )
    actgasdomiciliario = True if unidadEnConstruccion["attributes"]["act_gas"] == 1 else False
    acttelefono = True if unidadEnConstruccion["attributes"]["act_telefono"] == 1 else False
    actenergiaelectrica = (
        True if unidadEnConstruccion["attributes"]["act_energia"] == 1 else False
    )
    actalcantarillado = (
        True if unidadEnConstruccion["attributes"]["act_alcantarillado"] == 1 else False
    )
    actacueducto = (
        True if unidadEnConstruccion["attributes"]["act_alcantarillado"] == 1 else False
    )
    actuniconsobservaciones = (
        unidadEnConstruccion["attributes"]["act_observaciones"]
        if unidadEnConstruccion["attributes"]["act_observaciones"] != None
        else ''
    )
    actareaprivadaconstruida = (
        unidadEnConstruccion["attributes"]["act_area_privada"]
        if unidadEnConstruccion["attributes"]["act_area_privada"] != None
        else 0
    )
    actanioconstruccion = (
        unidadEnConstruccion["attributes"]["act_anio_construccion"]
        if unidadEnConstruccion["attributes"]["act_anio_construccion"] != None
        else 0
    )
    acttotalplantasunidad = (
        unidadEnConstruccion["attributes"]["act_total_plantas_unidad"]
        if unidadEnConstruccion["attributes"]["act_total_plantas_unidad"] != None
        else 0
    )
    acttotallocales = (
        unidadEnConstruccion["attributes"]["act_total_locales"]
        if unidadEnConstruccion["attributes"]["act_total_locales"] != None
        else 0
    )
    acttotalbanos = (
        unidadEnConstruccion["attributes"]["act_total_banos"]
        if unidadEnConstruccion["attributes"]["act_total_banos"] != None
        else 0
    )
    acttotalhabitaciones = (
        unidadEnConstruccion["attributes"]["act_total_habitaciones"]
        if unidadEnConstruccion["attributes"]["act_total_habitaciones"] != None
        else 0
    )
    acttipodominioid = (
        2 if unidadEnConstruccion["attributes"]["act_tipo_de_dominio"] == 1 else 1
    )
    actaltura = (
        unidadEnConstruccion["attributes"]["act_altura"]
        if unidadEnConstruccion["attributes"]["act_altura"] != None
        else 0
    )
    actareaprivadaconstruidaph = (
        unidadEnConstruccion["attributes"]["act_area_privada_cons"]
        if unidadEnConstruccion["attributes"]["act_area_privada_cons"] != None
        else 0
    )
    actareadigitalconstruida = (
        unidadEnConstruccion["attributes"]["SHAPE__Area"]
        if unidadEnConstruccion["attributes"]["SHAPE__Area"] != None
        else 0
    )
    actareaconstruida = (
        unidadEnConstruccion["attributes"]["act_area_construida"]
        if unidadEnConstruccion["attributes"]["act_area_construida"] != None
        else 0
    )
    actplantaubicacion = (
        unidadEnConstruccion["attributes"]["act_planta"]
        if unidadEnConstruccion["attributes"]["act_planta"] != None
        and unidadEnConstruccion["attributes"]["act_planta"] != "null"
        else 0
    )
    actavaluounidadconstruccion = (
        unidadEnConstruccion["attributes"]["act_avaluo_unidad"]
        if unidadEnConstruccion["attributes"]["act_avaluo_unidad"] != None
        and unidadEnConstruccion["attributes"]["act_avaluo_unidad"] != "null"
        else 0
    )
    ### aca hay algo extrañooo, se llama tipo unidad como uso.
    usoid = (
        unidadEnConstruccion["attributes"]["act_tipo_unidad_construccion"]
        if unidadEnConstruccion["attributes"]["act_tipo_unidad_construccion"] != None
        and unidadEnConstruccion["attributes"]["act_tipo_unidad_construccion"] != "null"
        else 0
    )
    actunidadcontruccionipmod = (
        unidadEnConstruccion["attributes"]["last_edited_user"]
        if unidadEnConstruccion["attributes"]["last_edited_user"] != None
        and unidadEnConstruccion["attributes"]["last_edited_user"] != "null"
        else "No registra"
    )
    actunidadcontruccionusumod = (
        unidadEnConstruccion["attributes"]["last_edited_user"]
        if unidadEnConstruccion["attributes"]["last_edited_user"] != None
        and unidadEnConstruccion["attributes"]["last_edited_user"] != "null"
        else "No registra"
    )
    actunidadcontruccionfechedit = datetime.fromtimestamp(
        (unidadEnConstruccion["attributes"]["last_edited_date"]) / 1000
    )
    actunidadcontruccionfechcrea = datetime.fromtimestamp(
        (unidadEnConstruccion["attributes"]["created_date"]) / 1000
        if unidadEnConstruccion["attributes"]["created_date"] != None
        else 0
    )
    actunidadcontruccionusucre = (
        unidadEnConstruccion["attributes"]["created_user"]
        if unidadEnConstruccion["attributes"]["created_user"] != None
        and unidadEnConstruccion["attributes"]["created_user"] != "null"
        else "No registra"
    )
    # # # # # # # # # # # # # # # # # # # # # # #            C A L I F I C A C I O N E S                 # # # # # # # # # # # # # # # # # # # # # # # #

    # No convencional
    anexotipo_id = (
        unidadEnConstruccion["attributes"]["act_tipo_anexo"] + 1
        if unidadEnConstruccion["attributes"]["act_tipo_anexo"]
        else None
    )
    actpuntaje = unidadEnConstruccion["attributes"]["act_puntaje_noconvencional"]
    # Tipología Convencional
    tipologiatipo_id = (
        unidadEnConstruccion["attributes"]["act_tipo_tipologia"]
        if unidadEnConstruccion["attributes"]["act_tipo_tipologia"]
        else 25
    )
    actotrotipologia = (
        unidadEnConstruccion["attributes"]["act_otro_tipo"]
        if unidadEnConstruccion["attributes"]["act_otro_tipo"]
        else "No registra"
    )
    # califConvercional
    #   CLASES
    # estructura
    estructura_estadoconservacion_id = (
        ((unidadEnConstruccion["attributes"]["estructura_grupocalif4"]) - 15)
        if unidadEnConstruccion["attributes"]["estructura_grupocalif4"] != "null"
        and unidadEnConstruccion["attributes"]["estructura_grupocalif4"] != None
        else None
    )
    estructura_cubierta_id = (
        ((unidadEnConstruccion["attributes"]["estructura_grupocalif3"]))
        if unidadEnConstruccion["attributes"]["estructura_grupocalif3"]
        and unidadEnConstruccion["attributes"]["estructura_grupocalif3"] != "null"
        else None
    )
    estructura_muros_id = (
        ((unidadEnConstruccion["attributes"]["estructura_grupocalif2"]))
        if unidadEnConstruccion["attributes"]["estructura_grupocalif2"]
        and unidadEnConstruccion["attributes"]["estructura_grupocalif2"] != "null"
        else None
    )
    estructura_armazon_id = (
        ((unidadEnConstruccion["attributes"]["estructura_grupocalif"]))
        if unidadEnConstruccion["attributes"]["estructura_grupocalif"]
        and unidadEnConstruccion["attributes"]["estructura_grupocalif"] != "null"
        else None
    )
    estructura = [
        estructura_armazon_id,
        estructura_muros_id,
        estructura_cubierta_id,
    ]

    # acabados
    acabados_estadoconservacion_id = (
        ((unidadEnConstruccion["attributes"]["acabados_grupocalif3"]) - 15)
        if unidadEnConstruccion["attributes"]["acabados_grupocalif3"]
        and unidadEnConstruccion["attributes"]["acabados_grupocalif3"] != "null"
        else None
    )
    acabados_pisos_id = (
        ((unidadEnConstruccion["attributes"]["acabados_grupocalif2"]) - 4)
        if unidadEnConstruccion["attributes"]["acabados_grupocalif2"]
        and unidadEnConstruccion["attributes"]["acabados_grupocalif2"] != "null"
        else None
    )
    acabados_curbimientoMuros_id = (
        ((unidadEnConstruccion["attributes"]["acabados_grupocalif1"]) - 4)
        if unidadEnConstruccion["attributes"]["acabados_grupocalif1"]
        and unidadEnConstruccion["attributes"]["acabados_grupocalif1"] != "null"
        else None
    )
    acabados_fachada_id = (
        ((unidadEnConstruccion["attributes"]["acabados_grupocalif0"]) - 4)
        if unidadEnConstruccion["attributes"]["acabados_grupocalif0"]
        and unidadEnConstruccion["attributes"]["acabados_grupocalif0"] != "null"
        else None
    )
    acabados = [
        acabados_fachada_id,
        acabados_curbimientoMuros_id,
        acabados_pisos_id,
    ]

    # baños
    baño_estadoConservacion_id = (
        ((unidadEnConstruccion["attributes"]["bano_grupocalif3"]) - 15)
        if unidadEnConstruccion["attributes"]["bano_grupocalif3"]
        and unidadEnConstruccion["attributes"]["bano_grupocalif3"] != "null"
        else None
    )
    baño_mobiliario_id = (
        ((unidadEnConstruccion["attributes"]["bano_grupocalif2"]) - 4)
        if unidadEnConstruccion["attributes"]["bano_grupocalif2"]
        and unidadEnConstruccion["attributes"]["bano_grupocalif2"] != "null"
        else None
    )
    baño_enchapes_id = (
        ((unidadEnConstruccion["attributes"]["bano_grupocalif1"]) - 4)
        if unidadEnConstruccion["attributes"]["bano_grupocalif1"]
        and unidadEnConstruccion["attributes"]["bano_grupocalif1"] != "null"
        else None
    )
    baño_tamaño_id = (
        ((unidadEnConstruccion["attributes"]["bano_grupocalif0"]) - 4)
        if unidadEnConstruccion["attributes"]["bano_grupocalif0"]
        and unidadEnConstruccion["attributes"]["bano_grupocalif0"] != "null"
        else None
    )
    baños = [baño_tamaño_id, baño_enchapes_id, baño_mobiliario_id]

    # cocinas
    cocina_estadoConservacion_id = (
        ((unidadEnConstruccion["attributes"]["cocina_grupocalif3"]) - 15)
        if unidadEnConstruccion["attributes"]["cocina_grupocalif3"]
        and unidadEnConstruccion["attributes"]["cocina_grupocalif3"] != "null"
        else None
    )
    cocina_mobiliario_id = (
        ((unidadEnConstruccion["attributes"]["cocina_grupocalif2"]) - 4)
        if unidadEnConstruccion["attributes"]["cocina_grupocalif2"]
        and unidadEnConstruccion["attributes"]["cocina_grupocalif2"] != "null"
        else None
    )
    cocina_enchapes_id = (
        ((unidadEnConstruccion["attributes"]["cocina_grupocalif1"]) - 4)
        if unidadEnConstruccion["attributes"]["cocina_grupocalif1"]
        and unidadEnConstruccion["attributes"]["cocina_grupocalif1"] != "null"
        else None
    )
    cocina_tamaño_id = (
        ((unidadEnConstruccion["attributes"]["cocina_grupocalif0"]) - 4)
        if unidadEnConstruccion["attributes"]["cocina_grupocalif0"]
        and unidadEnConstruccion["attributes"]["cocina_grupocalif0"] != "null"
        else None
    )
    cocinas = [cocina_tamaño_id, cocina_enchapes_id, cocina_mobiliario_id]

    # Usos
    usoResidencial = unidadEnConstruccion["attributes"]["act_uso_construccin_residencial"]
    usoComercial = unidadEnConstruccion["attributes"]["act_uso_construccion_comercial"]
    usoAnexo = unidadEnConstruccion["attributes"]["act_uso_construccion_anexo"]
    usoIndustrial = unidadEnConstruccion["attributes"][
        "act_uso_construccion_industrial"
    ]  ### arboletes es diferente
    usoInstitucional = unidadEnConstruccion["attributes"]["act_uso_cons_institucional"]

    if (
        usoResidencial != None
        and usoAnexo == None
        and usoIndustrial == None
        and usoInstitucional == None
        and usoComercial == None
    ):
        tipo = "res"
    elif (
        usoResidencial == None
        and usoAnexo == None
        and usoIndustrial == None
        and usoInstitucional == None
        and usoComercial != None
    ):
        tipo = "com"
    elif (
        usoResidencial == None
        and usoAnexo == None
        and usoIndustrial != None
        and usoInstitucional == None
        and usoComercial == None
    ):
        tipo = "com"  ## esto deberia ser industrial peros e trata como comercial
    elif (
        usoResidencial == None
        and usoAnexo == None
        and usoIndustrial == None
        and usoInstitucional != None
        and usoComercial == None
    ):
        tipo = "com"
    else:
        tipo = ""
    # Geometria

    actterrenogeo = unidadEnConstruccion["geometry"]["rings"]
    for ir in actterrenogeo:
        rings = []
        for ri in ir:
            irr = "{} {}".format(ri[0], ri[1])
            rings.append(irr)
        polygonRings = (
            "MULTIPOLYGON(("
            + str(rings)
            .replace("'", "")
            .replace("[", "(")
            .replace("]", ")")
            + "))"
        )

    actconstruccionid = id_construccion[2]

    UnidasdInsert = "INSERT INTO public.act_unidadconstruccion (actconstruccionid,actplantaubicacion,\
        actareaconstruida,actareadigitalconstruida,actareaprivadacontruidaph,actaltura,acttipodominioid,\
        acttipoconstruccionid,actunidadconsttipoid,actplantatipoid,acttotalhabitaciones,acttotalbanos,\
        acttotallocales,acttotalplantasunidad,actanioconstruccion,actavaluounidadconstruccion,\
        actareaprivadaconstruida,actuniconsobservaciones,actacueducto,actalcantarillado,\
        actenergiaelectrica,acttelefono,actgasdomiciliario,usoid,actunidadcontruccionipmod,\
        actunidadcontruccionusumod,actunidadcontruccionipcre,actunidadcontruccionfechcre,\
        actunidadcontruccionusucre,actunidadcontruccionfechmod,act_predioid,actunidadconstruccionestrec,\
        actunidadconstruccionestdig,actunidadconstruccionobsrec,actunidadconstrucciondig,\
        actunidadconstruccionobsestdig,actunidadconsgeo)\
        VALUES ({},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},'{}',{},{},{},{},{},{},'{}','{}','{}','{}','{}','{}',{},'L','L','Sin Observaciones',False,'NULL','{}') returning actunidadcontruccionid;".format(
        actconstruccionid,
        actplantaubicacion,
        actareaconstruida,
        actareadigitalconstruida,
        actareaprivadaconstruidaph,
        actaltura,
        acttipodominioid,
        acttipoconstruccionid,
        actunidadconsttipoid,
        actplantatipoid,
        acttotalhabitaciones,
        acttotalbanos,
        acttotallocales,
        acttotalplantasunidad,
        actanioconstruccion,
        actavaluounidadconstruccion,
        actareaprivadaconstruida,
        actuniconsobservaciones[:100],
        actacueducto,
        actalcantarillado,
        actenergiaelectrica,
        acttelefono,
        actgasdomiciliario,
        usoid,
        actunidadcontruccionipmod[0:20],
        actunidadcontruccionusumod,
        actunidadcontruccionusucre[0:20],
        actunidadcontruccionfechedit,
        actunidadcontruccionusucre,
        # actunidadcontruccionfechedit,
        datetime.now(),
        act_predioid,
        polygonRings,
    )

    try:
        cur.execute(UnidasdInsert)
        iuc += 1
        actunidadcontruccionid = cur.fetchone()[0]
    except Exception as e:
        print(
            "Error al insertar registro: {} en la tabla act_unidadconstruccion".format(
                UnidasdInsert
            ), e
        )

    tipologia = "INSERT INTO public.act_tipologiaconstruccion (actunidadcontruccionid,tipologiatipo_id,actotrotipologia,\
        acttipologiaconstruccionipmod,acttipologiaconstruccionfechmod,acttipologiaconstruccionusumod,acttipologiaconstruccionipcre,\
        acttipologiaconstruccionfechcre,acttipologiaconstruccionusucre) VALUES ({},{},'{}','{}','{}','{}','{}','{}','{}') returning 1;".format(
        actunidadcontruccionid,
        tipologiatipo_id,
        actotrotipologia,
        actunidadcontruccionipmod[:20],
        actunidadcontruccionfechedit,
        actunidadcontruccionusumod,
        actunidadcontruccionusucre[:20],
        actunidadcontruccionfechcrea,
        actunidadcontruccionusucre,
    )

    try:
        cur.execute(tipologia)
        tipologiaId = cur.fetchone()[0]
        controlCount += tipologiaId
    except Exception as e:
        print(
            "Error al insertar registro: {} en la tabla act_tipologiacinstruccion".format(
                tipologia
            ),
            e,
        )

    def updateUsoUnidad(uso):
        if uso:
            usoSelect = (
                "SELECT * FROM public.uso Where usoitfcode ={};".format(uso)
            )

            cur.execute(usoSelect)
            response = cur.fetchall()
            try:
                usoitfcode = response[0][0]
                unidadUpdate = "UPDATE public.act_unidadconstruccion	SET usoid={}	WHERE actunidadcontruccionid={};".format(
                    usoitfcode, actunidadcontruccionid
                )
                try:
                    cur.execute(unidadUpdate)
                except:
                    print(
                        "Registro de unidad con sentencia: {} no agregado ".format(
                            unidadUpdate
                        )
                    )
            except:
                pass

    # N O    C O N V E N C I O N A L
    if usoid == 4 and anexotipo_id:
        updateUsoUnidad(usoAnexo)

        # CALIFICACION NO CONVERNCIONAL 1
        noConvencioalInsert = "INSERT INTO public.act_califnoconvencion (actunidadcontruccionid,\
            anexotipo_id,actpuntaje,actcalifnoconvencionaipmod,actcalifnoconvencionafechmod,\
            actcalifnoconvencionausumod,actcalifnoconvencionaipcre,actcalifnoconvencionafechcre,\
            actcalifnoconvencionausucre)VALUES ({},{},{},'{}','{}','{}','{}','{}','{}') returning actcalifnoconvencionalid;".format(
            actunidadcontruccionid,
            anexotipo_id,
            actpuntaje,
            actavaluounidadconstruccion,
            # actunidadcontruccionfechedit,
            datetime.now(),
            actunidadcontruccionipmod,
            actunidadcontruccionusucre,
            actunidadcontruccionfechcrea,
            actunidadcontruccionusucre,
        )
        try:
            cur.execute(noConvencioalInsert)
            actunidadcontruccionid = cur.fetchone()
        except:
            print(
                "Error al insertar registro: {} en la tabla act_califnoconvencion".format(
                    noConvencioalInsert
                )
            )

    # C  O N V E N C I O N A L

    elif (
        estructura_armazon_id
        and acabados_fachada_id
        and acabados_estadoconservacion_id
        and estructura_estadoconservacion_id
    ):
        if usoid == 0:
            ACT_tipo_calificacion_id = 1

            updateUsoUnidad(usoResidencial)

        elif usoid == 1 or usoid == 3:
            ACT_tipo_calificacion_id = 3
            if usoInstitucional:
                updateUsoUnidad(usoInstitucional)
            elif usoComercial:
                updateUsoUnidad(usoComercial)

        elif usoid == 2:
            ACT_tipo_calificacion_id = 2
            updateUsoUnidad(usoIndustrial)

        califConvencional = "INSERT INTO public.act_califconvencional (calificartipo_id,acttotalcalificacion,actunidadcontruccionid,\
            actcalifconvencionaipmod,actcalifconvencionafechmod,actcalifconvencionausumod,actcalifconvencionaipcre,\
            actcalifconvencionafechcre,actcalifconvencionausucre)\
            VALUES ({},{},{},'{}','{}','{}','{}','{}','{}') returning actcalifconvencionalid;".format(
            ACT_tipo_calificacion_id,
            0,
            actunidadcontruccionid,
            actunidadcontruccionipmod[:20],
            # actunidadcontruccionfechedit,
            datetime.now(),
            actunidadcontruccionusumod,
            actunidadcontruccionusucre[:20],
            actunidadcontruccionfechcrea,
            actunidadcontruccionusucre,
        )
        try:
            cur.execute(califConvencional)
            actcalifconvencionalid = cur.fetchone()[0]

        except Exception as e:
            print(
                "Error al insertar registro: {} en la tabla act_califconvencional".format(
                    califConvencional
                ),
                e,
            )

        def populateGrupo_Object(groupArray, code, estado_conservacion):
            puntajeCount = 0
            # group array es un conjunto de calificaciones de las siguientes categorias: estructura, acabados, baños , cocinas
            if groupArray and code and estado_conservacion:
                grupoCalificacion = "INSERT INTO public.act_grupocalificacion (actcalifconvencionalid,clasecaliftipo_id,estadoconservacion_id,actsubtotal,\
                    actgrupocalifipmod,actgrupocaliffechmod,actgrupocalifusumod,actgrupocalifipcre,actgrupocaliffechcre,actgrupocalifusucre)\
                    VALUES ({},{},{},0,'{}','{}','{}','{}','{}','{}') returning actgrupocalifid;".format(
                    actcalifconvencionalid,
                    code,
                    estado_conservacion,
                    actunidadcontruccionipmod[:20],
                    # actunidadcontruccionfechedit,
                    datetime.now(),
                    actunidadcontruccionusumod,
                    actunidadcontruccionusucre[:20],
                    actunidadcontruccionfechcrea,
                    actunidadcontruccionusucre,
                )

                try:
                    cur.execute(grupoCalificacion)
                    actgrupocalifid = cur.fetchone()[0]

                except:
                    print(
                        "Error al insertar registro: {} en la tabla act_califnoconvencion".format(
                            grupoCalificacion
                        )
                    )
                if estado_conservacion == 1:
                    estadoConservacionPuntaje = 0
                elif estado_conservacion == 2:
                    estadoConservacionPuntaje = 2
                elif estado_conservacion == 3:
                    estadoConservacionPuntaje = 4
                elif estado_conservacion == 4:
                    estadoConservacionPuntaje = 5

                for o in groupArray:
                    if o:
                        if tipo == "res":
                            search = "residencial"
                        elif tipo == "com":
                            search = "comercial"

                        objetoConstruccionSearch = "SELECT tipoobjetoconstru_puntos, tipoobjetoconstru_id\
                            FROM public.tipoobjetoconstru\
                            WHERE tipoobjetoconstru_itfcode = {} \
                            AND tipoobjetoconstru_descripcion ILIKE '%{}%';".format(
                            o, search
                        )
                        # print(objetoConstruccionSearch)
                        cur.execute(objetoConstruccionSearch)
                        res = cur.fetchone()
                        tipoobjetoconstru_puntos = 0
                        tipoobjetoconstru_id = 0

                        if res:
                            tipoobjetoconstru_puntos = res[0]
                            tipoobjetoconstru_id = res[1]
                        else:
                            pass
                        # print(tipoobjetoconstru_puntos)
                        puntajeCount += tipoobjetoconstru_puntos
                        # print(puntajeCount)

                        objetoConstruccionInsert = "INSERT INTO public.act_objetoconstruccion (actgrupocalifid,actppuntos,actobjetoconstruccionipmod,\
                            actobjetoconstruccionfechmod,actobjetoconstruccionusumod,actobjetoconstruccionipcre,actobjetoconstruccionfechcre,\
                            actobjetoconstruccionusucre,tipoobjetoconstru_id)\
                            VALUES ({},{},'{}','{}','{}','{}','{}','{}',{}) returning actobjetoconstruccionid;".format(
                            actgrupocalifid,
                            tipoobjetoconstru_puntos,
                            actunidadcontruccionipmod[:20],
                            # actunidadcontruccionfechedit,
                            datetime.now(),
                            actunidadcontruccionusumod,
                            actunidadcontruccionusucre[:20],
                            actunidadcontruccionfechcrea,
                            actunidadcontruccionusucre,
                            tipoobjetoconstru_id,
                        )
                        try:
                            cur.execute(objetoConstruccionInsert)

                        except Exception as e:
                            print(
                                "Error al insertar registro: {} en la tabla act_objetoconstruccion".format(
                                    objetoConstruccionInsert
                                ),
                                e,
                            )

                    updateCalificacionSubTotal = "UPDATE public.act_grupocalificacion SET actsubtotal={} WHERE actgrupocalifid={};".format(
                        puntajeCount, actgrupocalifid
                    )
                    cur.execute(updateCalificacionSubTotal)

                return puntajeCount + estadoConservacionPuntaje
            else:
                return puntajeCount

        estructuraTotal = populateGrupo_Object(
            estructura, 1, estructura_estadoconservacion_id
        )
        acabadosTotal = populateGrupo_Object(
            acabados, 2, acabados_estadoconservacion_id
        )
        bañosTotal = populateGrupo_Object(
            baños, 3, baño_estadoConservacion_id
        )
        cocinasTotal = populateGrupo_Object(
            cocinas, 4, cocina_estadoConservacion_id
        )

        totalCalificacion = sumNumericVariables(
            cocinasTotal, bañosTotal, acabadosTotal, estructuraTotal
        )

        updateCalificacionTotal = "UPDATE public.act_califconvencional	SET acttotalcalificacion={}	WHERE actcalifconvencionalid={} returning actcalifconvencionalid;".format(
            totalCalificacion, actcalifconvencionalid
        )
        cur.execute(updateCalificacionTotal)

    conn.commit()

    control.append(unidadEnConstruccion)
    print("unidades validas e insertadas: {}".format(iuc))


def getPrediosAprobados(cur):
    selectPrediosAprobados = (
        "SELECT actpredionumpred FROM act_predio --WHERE actpredioestado ='S'"
    )
    cur.execute(selectPrediosAprobados)
    prediosAprobados = cur.fetchall()
    return prediosAprobados


def getCodigoConstruccion(unidad):
    return unidad["attributes"]["pk_constru"]


def getNpnConstruccion(construccion):
    return construccion["attributes"]["codigo_2"]


def getConstruccionesByNpn(npn, construccionesFeatures):
    filteredConstrucciones = [
        item for item in construccionesFeatures if npn == item["attributes"]["codigo"]
    ]
    return filteredConstrucciones


def groupUnidadesByTerreno(unidadConstruccionFeatures):
    unidadConstruccionFeatures.sort(key=lambda x: x["attributes"]["codigo"])
    # Group the data based on the 'code' value
    grouped_data = {
        key: list(group)
        for key, group in groupby(
            unidadConstruccionFeatures, key=lambda x: x["attributes"]["codigo"]
        )
    }

    return grouped_data


def groupUnidadesByConstruccion(unidadesAgrupadas):
    # for x in unidadesAgrupadas:
    #     cod_const = x["attributes"]["act_id_construccion"]
    #     print(cod_const)
    #     if cod_const == None:
    #         print(x)
    # print (unidadesAgrupadas)

    unidadesAgrupadas.sort(key=lambda x: x["attributes"]["act_id_construccion"])
    grouped_data = {
        key: list(group)
        for key, group in groupby(
            unidadesAgrupadas, key=lambda x: x["attributes"]["act_id_construccion"]
        )
    }

    return grouped_data


def createConstruccionesByNpn(codigo, unidadesAgrupadas):
    construccionesEnTerreno = {}
    if codigo in unidadesAgrupadas:
        unidadesEnTerreno = unidadesAgrupadas[codigo]
        construccionesEnTerreno = groupUnidadesByConstruccion(unidadesEnTerreno)

        # print("cantidad de construcciones: ", len(construccionesEnTerreno))

    return construccionesEnTerreno


def updateFeaturestoDb():
    conn = get_db_connection()
    cur = conn.cursor()
    prediosAprobados = [item[0] for item in getPrediosAprobados(cur)]

    # clean tables from db before inserting.
    # cleanTables(cur, conn)

    terrenoUrl = os.getenv("featureTerrenoQueryUrl")
    unidadConstruccionUrl = os.getenv("featureUnidadConstruccionQueryUrl")
    ofertaUrl = os.getenv("featureOfertasInmobiliarias")

    # get features from portal layers

    terrenoFeatures = getFeaturesFromPortal(terrenoUrl, generateToken(terrenoUrl))
    print("total terrenos en  portal", len(terrenoFeatures))

    terrenoFeatures = [
        item
        for item in terrenoFeatures
        if item["attributes"]["codigo"] in prediosAprobados
    ]

    terrenoFeatures = [
        item
        for item in terrenoFeatures
        if item["attributes"]["last_edited_date"] != None
    ]
    print("predios aprobados", len(prediosAprobados))
    print("terreno con estado aprobado", len(terrenoFeatures))

    unidadConstruccionFeatures = getFeaturesFromPortal(
        unidadConstruccionUrl, generateToken(unidadConstruccionUrl)
    )

    unidadConstruccionFeatures = [
        item
        for item in unidadConstruccionFeatures
        if item["attributes"]["codigo"] != None
        and item["attributes"]["codigo"] != ""
        and item["attributes"]["act_id_construccion"] != None
    ]

    print("cantidad de unidades en portal", len(unidadConstruccionFeatures))
    ofertaFeature = getFeaturesFromPortal(ofertaUrl, generateToken(ofertaUrl))
    print("Cantidad ofertas inmobiliarias", len(ofertaFeature))

    unidadesAgrupadas = groupUnidadesByTerreno(unidadConstruccionFeatures)

    ##### this works because of map function.
    # unidadCodigos = list(map(getCodigoConstruccion, unidadConstruccionFeatures))
    # unidadCodigos = [item for item in unidadCodigos if item != None]
    # print("unidades con pk construccion", len(unidadCodigos))
    # construccionFeatures = [
    #     item
    #     for item in construccionFeatures
    #     if item["attributes"]["pk_constru"] in unidadCodigos
    # ]
    # print("construcciones con unidades", len(construccionFeatures))

    # construccionNpn =  list(map(getNpnConstruccion, construccionFeatures))
    # print("npn en construcciones: ",len(construccionNpn))

    # construccionesnpn = [
    #     item
    #     for item in construccionFeatures
    #     if str(item["attributes"]["codigo_2"]) in terrenoNpn
    # ]

    # print(terrenoNpn)

    # print(construccionesnpn)
    # print(len(construccionesnpn))

    impactoOfertaInmobiliaria(ofertaFeature, cur, conn)
    impactoTerrenoConstruccion(terrenoFeatures, unidadesAgrupadas, cur, conn)
updateFeaturestoDb()
