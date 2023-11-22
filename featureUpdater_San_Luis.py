import csv
from dotenv import load_dotenv
import os
import psycopg2
import requests
import json
from datetime import datetime
from datetime import date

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


def impactoTerrenoConstruccion(terrenoFeatures, construccionFeatures, cur, conn):
    terrenosInsertados = 0
    construccionesInsertadas = 0

    for i in terrenoFeatures:
        npn = i["attributes"]["npn"]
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
        actley56 = True if i["attributes"]["act_ley56"] == 1 else False
        acttipoviaid = (
            i["attributes"]["clase_via"]
            if i["attributes"]["clase_via"] != None
            and i["attributes"]["clase_via"] != "null"
            and i["attributes"]["clase_via"] != 0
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
            and i["attributes"]["codificacion"] != 0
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
            else "usuario"
        )
        actterrenofechmod = datetime.fromtimestamp(
            (i["attributes"]["last_edited_date"]) / 1000
            if i["attributes"]["last_edited_date"] != None
            else 1698791708
        )
        actterrenousumod = (
            i["attributes"]["last_edited_user"]
            if i["attributes"]["last_edited_user"] != None
            and i["attributes"]["last_edited_user"] != "null"
            else "usuario"
        )
        actterrenoipcre = (
            i["attributes"]["created_user"]
            if i["attributes"]["created_user"] != None
            and i["attributes"]["created_user"] != "null"
            else "usuario"
        )
        actterrenofechcre = datetime.fromtimestamp(
            (i["attributes"]["created_date"]) / 1000
            if i["attributes"]["created_date"] != None
            else 1698791708  # corresponde al 31 de octubre de 2023
        )
        actterrenousucre = (
            i["attributes"]["created_user"]
            if i["attributes"]["created_user"] != None
            and i["attributes"]["created_user"] != "null"
            else "usuario"
        )
        ### se cambio lind por ind
        lindNorte = (
            i["attributes"]["lind"]
            if i["attributes"]["lind"] != None
            else "No registra"
        )
        lindSur = (
            i["attributes"]["act_lindsur"]
            if i["attributes"]["act_lindsur"] != None
            else "No registra"
        )
        lindOriente = (
            i["attributes"]["act_linor"]
            if i["attributes"]["act_linor"] != None
            else "No registra"
        )
        lindOccidente = (
            i["attributes"]["act_linocc"]
            if i["attributes"]["act_linocc"] != None
            else "No registra"
        )
        linderos = [lindNorte, lindSur, lindOriente, lindOccidente]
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
            else datetime.fromtimestamp(1698791708)
        )
        tipoidentificacion_id = (
            int(i["attributes"]["tipo_de_documento_reconocedor"])
            if i["attributes"]["tipo_de_documento_reconocedor"] != None
            and i["attributes"]["tipo_de_documento_reconocedor"].isnumeric()
            and int(i["attributes"]["tipo_de_documento_reconocedor"]) < 8
            else 1
        )
        actnumdocreconocedor = (
            i["attributes"]["numero_de"]
            if i["attributes"]["numero_de"] != None
            else "No registra"
        )
        # actprimernomreconocedor = (
        #     i["attributes"]["segundo_nombre_reconocedor"]
        #     if i["attributes"]["segundo_nombre_reconocedor"] != None
        #     else "No registra"
        # )

        """este es el primer nombre del reconocedor en la nueva gdb"""

        actprimernomreconocedor = (
            i["attributes"]["primer_nobre_reconocedor"]
            if i["attributes"]["primer_nobre_reconocedor"] != None
            else "No registra"
        )

        actsegnomreconocedor = (
            i["attributes"]["segundo_nombre_del_reconocedor"]
            if i["attributes"]["segundo_nombre_del_reconocedor"] != None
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
            if i["attributes"]["acta_de_colindancia"] == True
            or i["attributes"]["acta_de_colindancia"] == False
            else False
        )
        actdespojoabandono = (
            i["attributes"]["despojo_o_abandono"]
            if i["attributes"]["acta_de_colindancia"] == True
            or i["attributes"]["acta_de_colindancia"] == False
            else False
        )
        actestratoid = (
            i["attributes"]["estrato"] + 2 if i["attributes"]["estrato"] != None else 7
        )
        actotroestrato = (
            i["attributes"]["otro_estrato_"]
            if i["attributes"]["otro_estrato_"] != None
            else 0
        )

        actrelacionpredioid = (
            i["attributes"]["actrelacionpredioid"]
            if i["attributes"]["actrelacionpredioid"] != None
            and i["attributes"]["actrelacionpredioid"] != " "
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

        actterrenogeo = i["geometry"]["rings"]

        matricula = (
            i["attributes"]["foliomatri"] if i["attributes"]["foliomatri"] else '-99999'
        )

     
        ficha = i["attributes"]["ficha"] if i["attributes"]["ficha"] else '-99999'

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

        if matricula == "000" or matricula == "0":
            # busca por ficha
            selectActPredio = "select actpredioid from act_predio ap where cast (actpredionupre as numeric)  = {} and actpredionupre != '' and actpredioestado = 'S' and sueloid = 1;".format( 
                int(ficha)
            )
           
        else:
            # busca por matricula
            selectActPredio = "select  actpredioid  from act_predio ap where actprediomatricula = '{}' and actpredioestado = 'S' and sueloid = 1;".format(  #
                matricula
            )

        cur.execute(selectActPredio)
        predio_id_encontrado = cur.fetchone()
        # print(predio_id_encontrado)
        if predio_id_encontrado:
            # print(matricula)
            predioid = predio_id_encontrado[0]
            # print(predioid)
        else:

            print("aca no se encontro un predio")
            continue

        terrenoSelect = "SELECT actterrenofechmod from public.act_terreno where actpredioid = {};".format(
            predioid
        )

        updateTerreno = "UPDATE public.act_terreno	SET actterrenousumod='{}',actterrenousucre='{}',actterrenoobsrec='{}',\
            actnumeropredial='{}',actinfluenciaviaid={},acttipoviaid={},actmanzanaveredacod={},actareadigitalterreno={},\
            actterrenoipmod='{}',actestadoviaid={},acttopografiaid={},actterrenofechmod='{}',actley56={},actdestinacionid={},\
            actareaterreno={},actterrenofechcre='{}' WHERE actpredioid={};".format(
            actterrenousumod,
            actterrenousucre,
            actobservaciones,
            npn,
            actinfluenciaviaid,
            acttipoviaid,
            npn[14:17],
            actareadigitalterreno,
            actterrenoipmod,
            actestadoviaid,
            acttopografiaid,
            actterrenofechmod,
            actley56,
            actdestinacionid,
            actareaterreno,
            actterrenofechcre,
            predioid,
        )
        insertTerreno = "INSERT INTO public.act_terreno (actpredioid,actareaterreno,actareadigitalterreno,\
            actavaluoterreno,actmanzanaveredacod,actnumeropredial,actley56,acttipoviaid,actestadoviaid,\
            actinfluenciaviaid,acttopografiaid,actdestinacionid,actterrenoipmod,actterrenofechmod,\
            actterrenousumod,actterrenoipcre,actterrenofechcre,actterrenousucre,actterrenodig,\
            actterrenoobsrec,actterrenoestrec,actterrenoobsestdig,actterrenoestdig,actterrenogeo)\
            VALUES ({},{},{},1,{},'{}',{},{},{},{},{},{},'{}','{}','{}','{}','{}','{}',False,'{}','f','sin observaciones','f', '{}') returning actterrenoid;".format(
            predioid,
            actareaterreno,
            actareadigitalterreno,
            npn[14:17],
            npn,
            actley56,
            acttipoviaid,
            actestadoviaid,
            actinfluenciaviaid,
            acttopografiaid,
            actdestinacionid,
            actterrenoipmod,
            actterrenofechmod,
            # datetime.now(),
            actterrenousumod,
            actterrenoipcre,
            actterrenofechcre,
            actterrenousucre,
            actobservaciones,
            polygonRings,
        )
        # siempre es igual a 1
        actpuntocardinalid = 1
        for index, lin in enumerate(linderos):
            actpuntocardinalid = index + 1

            selectLinderos = "SELECT actlinderoid, actlinderofechmod FROM act_linderos WHERE actpredioid = {} AND actpuntocardinalid = {};".format(
                predioid, actpuntocardinalid
            )

            insertLinderos = "INSERT INTO public.act_linderos (actpredioid,actpuntocardinalid,actlinderodes,actlinderoipmod,\
                actlinderofechmod,actlinderousumod,actlinderoactpredioipcre,actlinderofechcre,actlinderousucre)\
                VALUES ({},{},'{}','{}','{}','{}','{}','{}','{}');".format(
                predioid,
                actpuntocardinalid,
                lin[0:199],
                actterrenoipmod,
                actterrenofechmod,
                # datetime.now(),
                actterrenousumod,
                actterrenousucre,
                actterrenofechcre,
                actterrenousucre,
            )

            updateLinderos = "UPDATE public.act_linderos SET  actlinderodes = '{}',\
                actlinderoipmod = '{}', actlinderofechmod = '{}', actlinderousumod = '{}', actlinderoactpredioipcre = '{}',\
                actlinderofechcre = '{}', actlinderousucre = '{}' WHERE actpredioid = {} AND actpuntocardinalid = {};".format(
                lin,
                actterrenoipmod[:20],
                actterrenofechmod,
                # datetime.now(),
                actterrenousumod[:20],
                actterrenousucre[:20],
                actterrenofechcre,
                actterrenousucre[:20],
                predioid,
                actpuntocardinalid,
            )
            cur.execute(selectLinderos)
            linderoUpdates = cur.fetchone()

            if linderoUpdates:
                lastEditedDateLinderos = linderoUpdates[1]
                if lastEditedDateLinderos != actterrenofechmod:
                    try:
                        cur.execute(updateLinderos)
                        # print('se actualizo un terreno')
                    except Exception as e:
                        print(
                            "Error en Update a la tabla linderos con la sentencia: , {}".format(
                                updateLinderos
                            ),
                            e,
                        )
            else:
                try:
                    cur.execute(insertLinderos)
                except Exception as e:
                    print(
                        "Error en insert a la tabla linderos con la sentencia: , {}".format(
                            insertLinderos
                        ),
                        e,
                    )

        cur.execute(terrenoSelect)

        terrenoUpdates = cur.fetchone() if cur.fetchone() else 0

        # if terrenoUpdates:
        #     last_edited_date = terrenoUpdates[0]

        #     if last_edited_date != actterrenofechmod:
        #         try:
        #             cur.execute(updateTerreno)
        #             # cantidadTerrenoUpdates += 1

        #         except Exception as e:
        #             print(
        #                 "Error en Update a la tabla terreno con la sentencia: , {}".format(
        #                     updateTerreno
        #                 ),
        #                 e,
        #             )
        # else:
        try:
            cur.execute(insertTerreno)
            terrenosInsertados += 1
        except Exception as e:
            print(
                "Error al impactar la tabla terreno con la sentencia: , {}".format(
                    insertTerreno
                ),
                e,
            )

        # print(res)
        selectDatosLevantamiento = "SELECT actdatoslevantamientoid, act_datoslevantamientofechmod FROM act_datoslevantamiento WHERE actpredioid = {}".format(
            predioid
        )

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
            actobservaciones,
            actfechavisitapredial,
            tipoidentificacion_id,
            actnumdocreconocedor,
            actprimernomreconocedor,
            actsegnomreconocedor,
            actprimerapellrecon,
            actsegapellrecon,
            actresultadovisitaid,
            actotroresultadovisita,
            actsuscribeactacolin,
            actdespojoabandono,
            actestratoid,
            actotroestrato,
            actterrenoipmod,
            actterrenofechmod,
            # datetime.now(),
            actterrenousumod,
            actterrenoipcre,
            actterrenofechcre,
            actterrenousucre,
        )

        updateDatosLevantamiento = "UPDATE public.act_datoslevantamiento SET\
            acttienearearegistra = {},actarearegistral = {}, actproccatastralregistralid = {},\
            actobservaciones = '{}', actfechavisitapredial = '{}', tipoidentificacion_id = {}, actnumdocreconocedor = '{}',\
            actprimernomreconocedor = '{}', actsegnomreconocedor = '{}', actprimerapellrecon = '{}', actsegapellrecon = '{}',\
            actresultadovisitaid = {}, actotroresultadovisita = '{}', actsuscribeactacolin = {}, actdespojoabandono = {},\
            actestratoid = {}, actotroestrato = '{}', act_datoslevantamientoipmod = '{}', act_datoslevantamientofechmod = '{}',\
            act_datoslevantamientousumod = '{}', act_datoslevantamientoipcre = '{}', act_datoslevantamientofechcre = '{}', act_datoslevantamientousucre = '{}'\
            WHERE actpredioid = {}   returning actdatoslevantamientoid;".format(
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
            actterrenofechmod,
            # datetime.now(),
            actterrenousumod[:19],
            actterrenoipcre[:19],
            actterrenofechcre,
            actterrenousucre[:19],
            predioid,
        )

        cur.execute(selectDatosLevantamiento)

        datosLevantamientoUpdates = cur.fetchone()

        if datosLevantamientoUpdates:
            actdatoslevantamientoid = datosLevantamientoUpdates[0]
            lastEditedDateDatosLev = datosLevantamientoUpdates[1]

            if lastEditedDateDatosLev != actterrenofechmod:
                try:
                    cur.execute(updateDatosLevantamiento)
                except Exception as e:
                    print(
                        "Error en Update a la tabla terreno con la sentencia: , {}".format(
                            updateDatosLevantamiento
                        ),
                        e,
                    )
        else:
            try:
                cur.execute(insertDatosLevantamiento)
                actdatoslevantamientoid = cur.fetchone()[0]
            except Exception as e:
                print(
                    "Error en el Insert a la tabla datos levantamiento con la sentencia: {} ".format(
                        insertDatosLevantamiento
                    ),
                    e,
                )

        selectContactoVisita = "SELECT actcontactovisitaid, actcontactovisitafechmod FROM act_contactovisita WHERE actdatoslevantamientoid = {}".format(
            actdatoslevantamientoid
        )

        insertContactoVisita = "INSERT INTO public.act_contactovisita (actautorizanotificaciones,actcorreoelectronico,actcelular,\
            actdomicilionotificaciones,actrelacionpredioid,actsegundoapellido,actprimerapellido,actsegundonombre,actprimernombre,\
            actnumerodocumento,actdatoslevantamientoid,actcontactovisitaipmod,actcontactovisitafechmod,actcontactovisitausumod,\
            actcontactovisitaipcre,actcontactovisitafechcre,actcontactovisitausucre, acttipoidentificacion_id)\
            VALUES ({},'{}','{}','{}',{},'{}','{}','{}','{}','{}',{},'{}','{}','{}','{}','{}','{}', {});".format(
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
            actterrenoipmod,
            actterrenofechmod,
            # datetime.now(),
            actterrenousumod,
            actterrenoipcre,
            actterrenofechcre,
            actterrenousucre,
            tipoidentificacion_id,
        )

        updateContactoVisita = "UPDATE public.act_contactovisita SET actautorizanotificaciones = {}, actcorreoelectronico ='{}' , actcelular = '{}',\
            actdomicilionotificaciones = '{}', actrelacionpredioid = {}, actsegundoapellido = '{}', actprimerapellido = '{}', actsegundonombre = '{}', actprimernombre = '{}',\
            actnumerodocumento = '{}',  actcontactovisitaipmod = '{}', actcontactovisitafechmod = '{}', actcontactovisitausumod = '{}',\
            actcontactovisitaipcre = '{}', actcontactovisitafechcre = '{}', actcontactovisitausucre = '{}'  WHERE actdatoslevantamientoid = {}; ".format(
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
            actterrenoipmod[:19],
            actterrenofechmod,
            # datetime.now(),
            actterrenousumod[:19],
            actterrenoipcre[:19],
            actterrenofechcre,
            actterrenousucre[:19],
            actdatoslevantamientoid,
        )
        cur.execute(selectContactoVisita)
        contactoVisitaUpdates = cur.fetchone()

        if contactoVisitaUpdates:
            lastEditedDateContactoVisita = contactoVisitaUpdates[1]

            if lastEditedDateContactoVisita != actterrenofechmod:
                try:
                    cur.execute(updateContactoVisita)
                except Exception as e:
                    print(
                        "Error en el Insert a la tabla ContactoVisita, con la sentencia: {}".format(
                            updateContactoVisita
                        ),
                        e,
                    )
        else:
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

        construccionesTerreno = getConstruccionesByNpn(ficha, construccionFeatures)

        for construccion in construccionesTerreno:
            # if (npn == v['attributes']['codigo']):
            """this defines if row is PH, NPH or MEJORA"""

            tipo = int(construccion["attributes"]["npn"][21])

            if tipo == 5:
                print(tipo)
                selectPredioIdMejora = "SELECT actpredioid FROM act_predio WHERE actpredionumpred ={}".format(
                    construccion["attributes"]["npn"]
                )

                cur.execute(selectPredioIdMejora)
                predioid = cur.fecthone()

            actnumeropisos = (
                construccion["attributes"]["act_numero_pisos"]
                if construccion["attributes"]["act_numero_pisos"] != "null"
                and construccion["attributes"]["act_numero_pisos"] != None
                else 0
            )
            actnumerosotanos = (
                construccion["attributes"]["act_numero_mezani"]
                if construccion["attributes"]["act_numero_mezani"] != "null"
                and construccion["attributes"]["act_numero_mezani"] != None
                else 0
            )
            actnumeromezani = (
                construccion["attributes"]["act_numero_sotanos"]
                if construccion["attributes"]["act_numero_sotanos"] != "null"
                and construccion["attributes"]["act_numero_sotanos"] != None
                else 0
            )
            actnumerosemisotanos = (
                construccion["attributes"]["act_numero_semisotanos"]
                if construccion["attributes"]["act_numero_semisotanos"] != "null"
                and construccion["attributes"]["act_numero_semisotanos"] != None
                else 0
            )
            actanoconstruccion = (
                construccion["attributes"]["act_anio_construccion"]
                if construccion["attributes"]["act_anio_construccion"] != "null"
                and construccion["attributes"]["act_anio_construccion"] != None
                else 0
            )
            actavaluoconstruccion = (
                construccion["attributes"]["act_avaluo_construccion"]
                if construccion["attributes"]["act_avaluo_construccion"] != "null"
                and construccion["attributes"]["act_avaluo_construccion"] != None
                else 0
            )
            actareaplanoconstruccion = (
                construccion["attributes"]["act_area_plano_construccion"]
                if construccion["attributes"]["act_area_plano_construccion"] != "null"
                and construccion["attributes"]["act_area_plano_construccion"] != None
                else 0
            )
            actconaltura = (
                construccion["attributes"]["act_altura"]
                if construccion["attributes"]["act_altura"] != "null"
                and construccion["attributes"]["act_altura"] != None
                else 0
            )
            actconobservaciones = (
                construccion["attributes"]["act_observaciones"][0:100].replace("'", "")
                if construccion["attributes"]["act_observaciones"] != "null"
                and construccion["attributes"]["act_observaciones"] != None
                else "Sin observaciones"
            )
            actareadigitalconstruccion = (
                construccion["attributes"]["SHAPE__Area"]
                if construccion["attributes"]["SHAPE__Area"] != "null"
                and construccion["attributes"]["SHAPE__Area"] != None
                else 0
            )

            act_pkconstruccion = (
                construccion["attributes"]["pk_construcción"]
                if construccion["attributes"]["pk_construcción"] != "null"
                and construccion["attributes"]["pk_construcción"] != None
                else 0
            )

            actconstruccionipmod = (
                construccion["attributes"]["last_edite"]
                if construccion["attributes"]["last_edite"] != "null"
                and construccion["attributes"]["last_edite"] != None
                else 0
            )

            actconstruccionfechmod = (
                datetime.fromtimestamp(
                    (construccion["attributes"]["last_edite"]) / 1000
                )
                if construccion["attributes"]["last_edite"] != "null"
                and construccion["attributes"]["last_edite"] != None
                else datetime.now()
            )
            actconstruccionusumod = (
                construccion["attributes"]["last_edite"]
                if construccion["attributes"]["last_edite"] != "null"
                and construccion["attributes"]["last_edite"] != None
                else 0
            )
            actconstruccionipcre = (
                construccion["attributes"]["created_us"]
                if construccion["attributes"]["created_us"] != "null"
                and construccion["attributes"]["created_us"] != None
                else 0
            )
            actconstruccionfechcre = (
                datetime.fromtimestamp(
                    (construccion["attributes"]["created_da"]) / 1000
                )
                if construccion["attributes"]["created_da"] != "null"
                and construccion["attributes"]["created_da"] != None
                else datetime.now()
            )
            actconstruccionusucre = (
                construccion["attributes"]["created_us"]
                if construccion["attributes"]["created_us"] != "null"
                and construccion["attributes"]["created_us"] != None
                else 0
            )
            nul = "null"
            default = 0
            try:
                actterrenogeo = construccion["geometry"]["rings"]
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
            except:
                polygonRingsV = "POLYGON((0 0, 0 1, 1 1, 1 0))"

            selectConstruccion = "SELECT act_pkconstruccion, actconstruccionfechmod FROM act_construccion WHERE act_pkconstruccion = '{}'".format(
                act_pkconstruccion
            )

            insertConstruccion = "INSERT INTO public.act_construccion (actpredioid,actidentificador,actnumeropisos,actnumerosotanos,\
                actnumeromezani,actnumerosemisotanos,actanoconstruccion,actavaluoconstruccion,actareaplanoconstruccion,actareadigitalconstruccion,\
                actconaltura,actconobservaciones,actusuacrea,actconstruccionipmod,actconstruccionfechmod,actconstruccionusumod,actconstruccionipcre,\
                actconstruccionfechcre,actconstruccionusucre,act_pkconstruccion,actconstruccionestdig,actconstrucciondig,actconstruccionobsrec,actconstruccionestrec,\
                actconstruccionobsestdig,actconstrucciongeo)\
                VALUES ({},'{}',{},{},{},{},{},{},{},{},{},'{}',{},'{}','{}','{}','{}','{}','{}','{}','L',False,'Sin Observaciones','F','Sin Observaciones','{}') RETURNING act_pkconstruccion, actpredioid;".format(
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
                actconstruccionipmod,
                actconstruccionfechmod,
                # datetime.now(),
                actconstruccionusumod,
                actconstruccionipcre,
                actconstruccionfechcre,
                actconstruccionusucre,
                act_pkconstruccion,
                polygonRingsV,
            )

            updateConstruccion = "UPDATE public.act_construccion SET actpredioid = {} ,actidentificador = '{}',actnumeropisos = {},actnumerosotanos = {},\
                actnumeromezani = {},actnumerosemisotanos = {},actanoconstruccion = {},actavaluoconstruccion = {},actareaplanoconstruccion = {},actareadigitalconstruccion ={} ,\
                actconaltura = {},actconobservaciones = '{}',actusuacrea = {}, actconstruccionipmod = '{}',actconstruccionfechmod = '{}',actconstruccionusumod = '{}',actconstruccionipcre = '{}',\
                actconstruccionfechcre = '{}',actconstruccionusucre = '{}',actconstruccionestdig = 'L',actconstrucciondig = False ,actconstruccionobsrec = 'Sin Observaciones',actconstruccionestrec = 'F',\
                actconstruccionobsestdig = 'Sin Observaciones',actconstrucciongeo = '{}'  WHERE act_pkconstruccion = '{}'".format(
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
                actconstruccionipmod,
                actconstruccionfechmod,
                # datetime.now(),
                actconstruccionusumod,
                actconstruccionipcre,
                actconstruccionfechcre,
                actconstruccionusucre,
                polygonRingsV,
                act_pkconstruccion,
            )

            cur.execute(selectConstruccion)
            construccionUpdates = cur.fetchone()
            if construccionUpdates:
                lastEditedDateConstruccion = construccionUpdates[1]
                act_pkconstruccion = construccionUpdates[0]

                if lastEditedDateConstruccion != actconstruccionfechmod:
                    try:
                        cur.execute(updateConstruccion)
                    except Exception as e:
                        print(
                            "Error al actualizar registro: {} en la tabla act_unidadconstruccion".format(
                                updateConstruccion
                            ),
                            e,
                        )
            else:
                try:
                    cur.execute(insertConstruccion)
                    construccionesInsertadas += 1
                except Exception as e:
                    print(
                        "Error en el Insert a la tabla Construcción con la sentencia: {}".format(
                            insertConstruccion
                        ),
                        e,
                    )

                    conn.commit()

    print("terreno inserts: {}".format(terrenosInsertados))
    print("construcciones insert :{}".format(construccionesInsertadas))
    return 0


def sumNumericVariables(var1, var2, var3, var4):
    variables = [var1, var2, var3, var4]
    total_sum = 0

    for var in variables:
        if var != "none" and isinstance(var, (int, float)):
            total_sum += var

    return total_sum


def impactoUnidadCalificacion(unidadConstruccionFeatures, cur, conn):
    control = []
    unidadesInsertadas = 0
    unidades_no_match = 0

    controlCount = 0
    for i in unidadConstruccionFeatures:
        pkc = i["attributes"]["pk_construcción"]

        if pkc:
            select = "SELECT actconstruccionid,act_pkconstruccion,actpredioid FROM public.act_construccion WHERE  act_pkconstruccion = '{}';".format(
                pkc
            )
            cur.execute(select)  # deberia traer resultado_visita_id

            register = cur.fetchone()

            # act_predioid = 0
            if register != None:
                """this looks for predio id based on npn in unidad construccion"""

                act_predioid = register[2]
                esPH = i["attributes"]["ph"] == 1
                matriculaPh = i["attributes"]["foliomatri"]
                fichaPh = i["attributes"]["ficha"]

                if esPH:
                    if matriculaPh == "000" or matriculaPh == "0" or matriculaPh == '':
                        # busca por ficha
                        selectPredioIdPh = "select actpredioid from act_predio ap where cast (actpredionupre as numeric)  = {} and actpredionupre != '' and actpredioestado = 'S' and sueloid = 1;".format( 
                            int(fichaPh)
                        )
                    
                    else:
                        # busca por matricula
                        selectPredioIdPh = "select  actpredioid  from act_predio ap where actprediomatricula = '{}' and actpredioestado = 'S' and sueloid = 1;".format(  #
                            matriculaPh
                        )
                    
                    cur.execute(selectPredioIdPh)
                    predio_id_existe = cur.fetchone()
                    # print(predio_id_existe)
                    if predio_id_existe:
                        act_predioid = predio_id_existe[0]
                    else:
                        print("no se encontró: ", int(i["attributes"]["foliomatri"]))
                        continue

                actplantatipoid = (
                    i["attributes"]["act_tipo_planta"]
                    if i["attributes"]["act_tipo_planta"]
                    else 1
                )
                actunidadconsttipoid = (
                    i["attributes"]["act_tipo_unidad_construccion"] + 1
                    if i["attributes"]["act_tipo_unidad_construccion"] != None
                    else 1
                )
                acttipoconstruccionid = (
                    2 if i["attributes"]["act_tipo_construccion"] == 1 else 1
                )
                actgasdomiciliario = True if i["attributes"]["act_gas"] == 1 else False
                acttelefono = True if i["attributes"]["act_telefono"] == 1 else False
                actenergiaelectrica = (
                    True if i["attributes"]["act_energia"] == 1 else False
                )
                actalcantarillado = (
                    True if i["attributes"]["act_alcantarillado"] == 1 else False
                )
                actacueducto = (
                    True if i["attributes"]["act_alcantarillado"] == 1 else False
                )
                actuniconsobservaciones = (
                    i["attributes"]["act_observaciones"]
                    if i["attributes"]["act_observaciones"] != None
                    else ""
                )
                actareaprivadaconstruida = (
                    i["attributes"]["act_area_privada"]
                    if i["attributes"]["act_area_privada"] != None
                    else 0
                )
                actanioconstruccion = (
                    i["attributes"]["act_anio_construccion"]
                    if i["attributes"]["act_anio_construccion"] != None
                    else 0
                )
                acttotalplantasunidad = (
                    i["attributes"]["act_total_plantas_unidad"]
                    if i["attributes"]["act_total_plantas_unidad"] != None
                    else 0
                )
                acttotallocales = (
                    i["attributes"]["act_total_locales"]
                    if i["attributes"]["act_total_locales"] != None
                    else 0
                )
                acttotalbanos = (
                    i["attributes"]["act_total_banos"]
                    if i["attributes"]["act_total_banos"] != None
                    else 0
                )
                acttotalhabitaciones = (
                    i["attributes"]["act_total_habitaciones"]
                    if i["attributes"]["act_total_habitaciones"] != None
                    else 0
                )
                acttipodominioid = (
                    2 if i["attributes"]["act_tipo_de_dominio"] == 1 else 1
                )
                actaltura = (
                    i["attributes"]["act_altura"]
                    if i["attributes"]["act_altura"] != None
                    else 0
                )
                actareaprivadacontruidaph = (
                    i["attributes"]["act_area_privada_cons"]
                    if i["attributes"]["act_area_privada_cons"] != None
                    else 0
                )
                actareadigitalconstruida = (
                    i["attributes"]["SHAPE__Area"]
                    if i["attributes"]["SHAPE__Area"] != None
                    else 0
                )
                actareaconstruida = (
                    i["attributes"]["act_area_construida"]
                    if i["attributes"]["act_area_construida"] != None
                    else 0
                )
                actplantaubicacion = (
                    i["attributes"]["act_planta_ubicacion"]
                    if i["attributes"]["act_planta_ubicacion"] != None
                    and i["attributes"]["act_planta_ubicacion"] != "null"
                    else 0
                )
                actavaluounidadconstruccion = (
                    i["attributes"]["act_avaluo_unidad"]
                    if i["attributes"]["act_avaluo_unidad"] != None
                    and i["attributes"]["act_avaluo_unidad"] != "null"
                    else 0
                )
                ### aca hay algo extrañooo, se llama tipo unidad como uso.
                usoid = (
                    i["attributes"]["act_tipo_unidad_construccion"]
                    if i["attributes"]["act_tipo_unidad_construccion"] != None
                    and i["attributes"]["act_tipo_unidad_construccion"] != "null"
                    else 0
                )
                actunidadcontruccionipmod = (
                    i["attributes"]["last_edited_user"]
                    if i["attributes"]["last_edited_user"] != None
                    and i["attributes"]["last_edited_user"] != "null"
                    else "No registra"
                )
                actunidadcontruccionusumod = (
                    i["attributes"]["last_edited_user"]
                    if i["attributes"]["last_edited_user"] != None
                    and i["attributes"]["last_edited_user"] != "null"
                    else "No registra"
                )
                actunidadcontruccionfechedit = datetime.fromtimestamp(
                    (i["attributes"]["last_edited_date"]) / 1000
                    if i["attributes"]["last_edited_date"] != None
                    else 1698812132
                )
                actunidadcontruccionfechcrea = datetime.fromtimestamp(
                    (i["attributes"]["created_date"]) / 1000
                    if i["attributes"]["created_date"] != None
                    else 1698812132
                )
                actunidadcontruccionusucre = (
                    i["attributes"]["created_user"]
                    if i["attributes"]["created_user"] != None
                    and i["attributes"]["created_user"] != "null"
                    else "No registra"
                )
                # # # # # # # # # # # # # # # # # # # # # # #            C A L I F I C A C I O N E S                 # # # # # # # # # # # # # # # # # # # # # # # #

                # No convencional
                anexotipo_id = (
                    i["attributes"]["act_tipo_anexo"] + 1
                    if i["attributes"]["act_tipo_anexo"]
                    else None
                )

                actpuntaje = i["attributes"]["act_puntaje_noconvencional"]
                # Tipología Convencional
                tipologiatipo_id = (
                    i["attributes"]["act_tipo_tipologia"]
                    if i["attributes"]["act_tipo_tipologia"]
                    else 25
                )
                actotrotipologia = (
                    i["attributes"]["act_otro_tipo"]
                    if i["attributes"]["act_otro_tipo"]
                    else "No registra"
                )
                # califConvercional
                #   CLASES
                # estructura
                estructura_estadoconservacion_id = (
                    ((i["attributes"]["estructura_grupocalif4"]) - 15)
                    if i["attributes"]["estructura_grupocalif4"] != "null"
                    and i["attributes"]["estructura_grupocalif4"] != None
                    else None
                )
                estructura_cubierta_id = (
                    ((i["attributes"]["estructura_grupocalif3"]))
                    if i["attributes"]["estructura_grupocalif3"]
                    and i["attributes"]["estructura_grupocalif3"] != "null"
                    else None
                )
                estructura_muros_id = (
                    ((i["attributes"]["estructura_grupocalif2"]))
                    if i["attributes"]["estructura_grupocalif2"]
                    and i["attributes"]["estructura_grupocalif2"] != "null"
                    else None
                )
                estructura_armazon_id = (
                    ((i["attributes"]["estructura_grupocalif"]))
                    if i["attributes"]["estructura_grupocalif"]
                    and i["attributes"]["estructura_grupocalif"] != "null"
                    else None
                )
                estructura = [
                    estructura_armazon_id,
                    estructura_muros_id,
                    estructura_cubierta_id,
                ]

                # acabados
                acabados_estadoconservacion_id = (
                    ((i["attributes"]["acabados_grupocalif3"]) - 15)
                    if i["attributes"]["acabados_grupocalif3"]
                    and i["attributes"]["acabados_grupocalif3"] != "null"
                    else None
                )
                acabados_pisos_id = (
                    ((i["attributes"]["acabados_grupocalif2"]) - 4)
                    if i["attributes"]["acabados_grupocalif2"]
                    and i["attributes"]["acabados_grupocalif2"] != "null"
                    else None
                )
                acabados_curbimientoMuros_id = (
                    ((i["attributes"]["acabados_grupocalif1"]) - 4)
                    if i["attributes"]["acabados_grupocalif1"]
                    and i["attributes"]["acabados_grupocalif1"] != "null"
                    else None
                )
                acabados_fachada_id = (
                    ((i["attributes"]["acabados_grupocalif0"]) - 4)
                    if i["attributes"]["acabados_grupocalif0"]
                    and i["attributes"]["acabados_grupocalif0"] != "null"
                    else None
                )
                acabados = [
                    acabados_fachada_id,
                    acabados_curbimientoMuros_id,
                    acabados_pisos_id,
                ]

                # baños
                baño_estadoConservacion_id = (
                    ((i["attributes"]["bano_grupocalif3"]) - 15)
                    if i["attributes"]["bano_grupocalif3"]
                    and i["attributes"]["bano_grupocalif3"] != "null"
                    else None
                )
                baño_mobiliario_id = (
                    ((i["attributes"]["bano_grupocalif2"]) - 4)
                    if i["attributes"]["bano_grupocalif2"]
                    and i["attributes"]["bano_grupocalif2"] != "null"
                    else None
                )
                baño_enchapes_id = (
                    ((i["attributes"]["bano_grupocalif1"]) - 4)
                    if i["attributes"]["bano_grupocalif1"]
                    and i["attributes"]["bano_grupocalif1"] != "null"
                    else None
                )
                baño_tamaño_id = (
                    ((i["attributes"]["bano_grupocalif0"]) - 4)
                    if i["attributes"]["bano_grupocalif0"]
                    and i["attributes"]["bano_grupocalif0"] != "null"
                    else None
                )
                baños = [baño_tamaño_id, baño_enchapes_id, baño_mobiliario_id]

                # cocinas
                cocina_estadoConservacion_id = (
                    ((i["attributes"]["cocina_grupocalif3"]) - 15)
                    if i["attributes"]["cocina_grupocalif3"]
                    and i["attributes"]["cocina_grupocalif3"] != "null"
                    else None
                )
                cocina_mobiliario_id = (
                    ((i["attributes"]["cocina_grupocalif2"]) - 4)
                    if i["attributes"]["cocina_grupocalif2"]
                    and i["attributes"]["cocina_grupocalif2"] != "null"
                    else None
                )
                cocina_enchapes_id = (
                    ((i["attributes"]["cocina_grupocalif1"]) - 4)
                    if i["attributes"]["cocina_grupocalif1"]
                    and i["attributes"]["cocina_grupocalif1"] != "null"
                    else None
                )
                cocina_tamaño_id = (
                    ((i["attributes"]["cocina_grupocalif0"]) - 4)
                    if i["attributes"]["cocina_grupocalif0"]
                    and i["attributes"]["cocina_grupocalif0"] != "null"
                    else None
                )
                cocinas = [cocina_tamaño_id, cocina_enchapes_id, cocina_mobiliario_id]

                # Usos
                usoResidencial = i["attributes"]["act_uso_construccin_residencial"]
                usoComercial = i["attributes"]["act_uso_construccion_comercial"]
                usoAnexo = i["attributes"]["act_uso_construccion_anexo"]
                usoIndustrial = i["attributes"][
                    "act_uso_construccin_industrial"
                    # "act_uso_construccion_industrial"
                ]  ### arboletes es diferente
                usoInstitucional = i["attributes"]["act_uso_cons_institucional"]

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

                actterrenogeo = i["geometry"]["rings"]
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

                actconstruccionid = register[0]

                unidadInsert = "INSERT INTO public.act_unidadconstruccion (actconstruccionid,actplantaubicacion,\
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
                    actareaprivadacontruidaph,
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
                    actuniconsobservaciones[:99],
                    actacueducto,
                    actalcantarillado,
                    actenergiaelectrica,
                    acttelefono,
                    actgasdomiciliario,
                    usoid,
                    actunidadcontruccionipmod,
                    actunidadcontruccionusumod,
                    actunidadcontruccionusucre,
                    actunidadcontruccionfechedit,
                    actunidadcontruccionusucre,
                    actunidadcontruccionfechedit,
                    # datetime.now(),
                    act_predioid,
                    polygonRings,
                )

                try:
                    cur.execute(unidadInsert)
                    unidadesInsertadas += 1
                    actunidadcontruccionid = cur.fetchone()[0]
                except Exception as e:
                    print(
                        "Error en insert a UnidadConstruccion, con la sentencia: {}".format(
                            unidadInsert
                        ),
                        e,
                    )

                tipologia = "INSERT INTO public.act_tipologiaconstruccion (actunidadcontruccionid,tipologiatipo_id,actotrotipologia,\
                    acttipologiaconstruccionipmod,acttipologiaconstruccionfechmod,acttipologiaconstruccionusumod,acttipologiaconstruccionipcre,\
                    acttipologiaconstruccionfechcre,acttipologiaconstruccionusucre) VALUES ({},{},'{}','{}','{}','{}','{}','{}','{}') returning 1;".format(
                    actunidadcontruccionid,
                    tipologiatipo_id,
                    actotrotipologia,
                    actunidadcontruccionipmod,
                    actunidadcontruccionfechedit,
                    actunidadcontruccionusumod,
                    actunidadcontruccionusucre,
                    actunidadcontruccionfechcrea,
                    actunidadcontruccionusucre,
                )

                try:
                    cur.execute(tipologia)
                    tipologiaId = cur.fetchone()[0]
                    controlCount += tipologiaId
                except Exception as e:
                    print(
                        "Error en insert a la tabla tipologia, con la sentencia: {}".format(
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
                if usoid == 4 and anexotipo_id and actpuntaje:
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
                    except Exception as e:
                        print(
                            "Error al insertar registro: {} en la tabla act_califnoconvencion".format(
                                noConvencioalInsert
                            ),
                            e,
                        )

                # C  O N V E N C I O N A L

                elif (
                    estructura_armazon_id
                    and acabados_fachada_id
                    and acabados_estadoconservacion_id
                    and estructura_estadoconservacion_id
                    and usoid != 4  # evitar que no convencionales entren en este if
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
                        actunidadcontruccionipmod,
                        # actunidadcontruccionfechedit,
                        datetime.now(),
                        actunidadcontruccionusumod,
                        actunidadcontruccionusucre,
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
                                actunidadcontruccionipmod,
                                # actunidadcontruccionfechedit,
                                datetime.now(),
                                actunidadcontruccionusumod,
                                actunidadcontruccionusucre,
                                actunidadcontruccionfechcrea,
                                actunidadcontruccionusucre,
                            )

                            try:
                                cur.execute(grupoCalificacion)
                                actgrupocalifid = cur.fetchone()[0]

                            except Exception as e:
                                print(
                                    "Error al insertar registro: {} en la tabla act_califnoconvencion".format(
                                        grupoCalificacion
                                    ),
                                    e,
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
                                    else:
                                        continue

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
                                        continue
                                    # print(tipoobjetoconstru_puntos)
                                    puntajeCount += tipoobjetoconstru_puntos
                                    # print(puntajeCount)

                                    objetoConstruccionInsert = "INSERT INTO public.act_objetoconstruccion (actgrupocalifid,actppuntos,actobjetoconstruccionipmod,\
                                        actobjetoconstruccionfechmod,actobjetoconstruccionusumod,actobjetoconstruccionipcre,actobjetoconstruccionfechcre,\
                                        actobjetoconstruccionusucre,tipoobjetoconstru_id)\
                                        VALUES ({},{},'{}','{}','{}','{}','{}','{}',{}) returning actobjetoconstruccionid;".format(
                                        actgrupocalifid,
                                        tipoobjetoconstru_puntos,
                                        actunidadcontruccionipmod,
                                        # actunidadcontruccionfechedit,
                                        datetime.now(),
                                        actunidadcontruccionusumod,
                                        actunidadcontruccionusucre,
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

                control.append(i)
            else:
                unidades_no_match += 1
    print("unidades validas e insertadas: {}".format(unidadesInsertadas))
    print(unidades_no_match)


def getPrediosAprobados(cur):
    selectMatriculasAprobadas = "select distinct actprediomatricula  from act_predio ap where actpredioestado = 'S' and sueloid = 1;"
    selectFichasAprobadas = "select distinct cast (actpredionupre as numeric)  from act_predio ap where actpredioestado = 'S' and sueloid = 1 and actpredionupre != '';"

    cur.execute(selectMatriculasAprobadas)
    matriculasAprobadas = cur.fetchall()

    cur.execute(selectFichasAprobadas)
    fichasAprobadas = cur.fetchall()

    return matriculasAprobadas, fichasAprobadas


def getCodigoConstruccion(unidad):
    return unidad["attributes"]["pk_construcción"]


def getNpnTerreno(terreno):
    return terreno["attributes"]["npn"]


def getPkPredioTerreno(terreno):
    return terreno["attributes"]["pk_predios"]


def getNpnConstruccion(construccion):
    return construccion["attributes"]["npn"]


def getConstruccionesByNpn(ficha, construccionesFeatures):
    # filteredConstrucciones = [
    #     item for item in construccionesFeatures if npn == item["attributes"]["codigo_2"]
    # ]
    """the operation matches construcciones in terrenos"""
    filteredConstrucciones = filter(
        # lambda item: item["attributes"]["npn"][:-5] + "0" * 5 == npn or item["attributes"]["ficha"] == ficha ,
        lambda item: int(item["attributes"]["ficha_join"])
        == int(ficha),  # or item["attributes"]["npn"][:-5] + "0" * 5 == npn
        construccionesFeatures,
    )

    return filteredConstrucciones


def updateFeaturestoDb():
    conn = get_db_connection()
    cur = conn.cursor()

    matriculaAprobados = [item[0] for item in getPrediosAprobados(cur)[0]]
    fichaAprobados = [item[0] for item in getPrediosAprobados(cur)[1]]

    # clean tables from db before inserting.
    cleanTables(cur, conn)

    terrenoUrl = os.getenv("featureTerrenoQueryUrl")
    construccionUrl = os.getenv("featureConstruccionQueryUrl")
    unidadConstruccionUrl = os.getenv("featureUnidadConstruccionQueryUrl")
    ofertaUrl = os.getenv("featureOfertasInmobiliarias")

    # get features from portal layers

    terrenoFeatures = getFeaturesFromPortal(terrenoUrl, generateToken(terrenoUrl))

    with open(r"output\total_terrenos_sl.csv", "w", newline="") as output_file:
        writer = csv.writer(output_file)
        for item in terrenoFeatures:
            writer.writerow(
                [
                    item["attributes"]["npn"],
                    item["attributes"]["foliomatri"],
                    item["attributes"]["ficha"],
                ]
            )

    print("total terrenos en fieldmaps: ", len(terrenoFeatures))

    terrenoMatriculaFeatures = [
        item
        for item in terrenoFeatures
        if item["attributes"]["foliomatri"] in matriculaAprobados
        and item["attributes"]["foliomatri"] not in ("0", "000")
    ]

    terrenoFichaFeatures = [
        item
        for item in terrenoFeatures
        if int(item["attributes"]["ficha"]) in fichaAprobados
        and item["attributes"]["foliomatri"] in ("0", "000")
    ]

    with open(
        r"output\terrenos_filtrado_aprobado_sl.csv", "w", newline=""
    ) as output_file:
        writer = csv.writer(output_file)
        for item in terrenoFeatures:
            writer.writerow(
                [
                    item["attributes"]["npn"],
                    item["attributes"]["foliomatri"],
                    item["attributes"]["ficha"],
                ]
            )

    print("terreno con matricula estado aprobado", len(terrenoMatriculaFeatures))
    print(
        "terreno con ficha estado aprobado y que no fue encontrado por matricula",
        len(terrenoFichaFeatures),
    )

    totalTerrenosAprobados = terrenoFichaFeatures + terrenoMatriculaFeatures
    print("total terrenos aprobados", len(totalTerrenosAprobados))

    construccionFeatures = getFeaturesFromPortal(
        construccionUrl, generateToken(construccionUrl)
    )

    print("total construcciones en capa: ", len(construccionFeatures))

    unidadConstruccionFeatures = getFeaturesFromPortal(
        unidadConstruccionUrl, generateToken(unidadConstruccionUrl)
    )

    print("total unidades en fieldmaps: ", len(unidadConstruccionFeatures))
    # ofertaFeature = getFeaturesFromPortal(ofertaUrl, generateToken(ofertaUrl))

    ##### this works because of map function.
    unidadCodigos = list(map(getCodigoConstruccion, unidadConstruccionFeatures))
    unidadCodigos = [item for item in unidadCodigos if item != None]
    print("unidades con pk construccion", len(unidadCodigos))

    # terrenoNpn = list(map(getNpnTerreno, terrenoFeatures))
    # terrenoPkPredio = list(map(getPkPredioTerreno, terrenoFeatures))

    construccionFeatures = [
        item
        for item in construccionFeatures
        if item["attributes"]["pk_construcción"] in unidadCodigos
    ]
    print("construcciones con unidades", len(construccionFeatures))

    # construccionesnpn = [
    #     item
    #     for item in construccionFeatures
    #     if
    #     #  item["attributes"]["npn"][:-5] + "0" * 5 in terrenoNpn
    #     # or
    #     item["attributes"]["ficha_join"] in fichaAprobados
    #     # if item["attributes"]["pk_predio"] in terrenoPkPredio

    # ]

    # print("construcciones con match en terreno:", len(construccionesnpn))
    # impactoOfertaInmobiliaria(ofertaFeature, cur, conn)
    impactoTerrenoConstruccion(totalTerrenosAprobados, construccionFeatures, cur, conn)
    impactoUnidadCalificacion(unidadConstruccionFeatures, cur, conn)


updateFeaturestoDb()
