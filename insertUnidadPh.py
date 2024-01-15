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


def sumNumericVariables(var1, var2, var3, var4):
    variables = [var1, var2, var3, var4]
    total_sum = 0

    for var in variables:
        if var != "none" and isinstance(var, (int, float)):
            total_sum += var

    return total_sum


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


def impactoUnidadCalificacion(unidadConstruccionFeatures, cur, conn):
    control = []
    unidadesInsertadas = 0
    controlCount = 0

    skipped = 0

    for i in unidadConstruccionFeatures:
        pk_para_join = i["attributes"]["pk_constru"]
        pkc = i["attributes"]["pk_construcciones"]

        if pkc:
            selectPkc = "SELECT actconstruccionid,act_pkconstruccion,actpredioid FROM public.act_construccion WHERE  act_pkconstruccion = '{}';".format(
                pk_para_join
            )
            cur.execute(selectPkc)  # deberia traer resultado_visita_id

            register = cur.fetchone()

            if register != None:
                """this looks for predio id based on npn in unidad construccion"""
                act_predioid = register[2]

                esPH = int(i["attributes"]["npn"][21])
                # esPH = i["attributes"]["ph"] == 1

                if esPH == 9:
                    # print(i["attributes"]["npn"][21])
                    selectPredioIdPh = "SELECT actpredioid FROM act_predio WHERE actpredionumpred ='{}' and actpredioestado = 'S'".format(
                        i["attributes"]["npn"]
                    )

                    cur.execute(selectPredioIdPh)
                    predio_id_existe = cur.fetchone()
                    # print(predio_id_existe)
                    if predio_id_existe:
                        # print("esto es ph")

                        act_predioid = predio_id_existe[0]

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
                        actgasdomiciliario = (
                            True if i["attributes"]["act_gas"] == 1 else False
                        )
                        acttelefono = (
                            True if i["attributes"]["act_telefono"] == 1 else False
                        )
                        actenergiaelectrica = (
                            True if i["attributes"]["act_energia"] == 1 else False
                        )
                        actalcantarillado = (
                            True
                            if i["attributes"]["act_alcantarillado"] == 1
                            else False
                        )
                        actacueducto = (
                            True
                            if i["attributes"]["act_alcantarillado"] == 1
                            else False
                        )
                        actuniconsobservaciones = (
                            i["attributes"]["act_observaciones"]
                            if i["attributes"]["act_observaciones"] != None
                            else 0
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
                            and i["attributes"]["act_tipo_unidad_construccion"]
                            != "null"
                            else 0
                        )
                        # actunidadcontruccionipmod = (
                        #     i["attributes"]["last_edited_user"]
                        #     if i["attributes"]["last_edited_user"] != None
                        #     and i["attributes"]["last_edited_user"] != "null"
                        #     else "No registra"
                        # )
                        actunidadcontruccionipmod = "usuario"
                        # actunidadcontruccionusumod = (
                        #     i["attributes"]["last_edited_user"]
                        #     if i["attributes"]["last_edited_user"] != None
                        #     and i["attributes"]["last_edited_user"] != "null"
                        #     else "No registra"
                        # )
                        actunidadcontruccionusumod = "usuario"
                        # actunidadcontruccionfechedit = datetime.fromtimestamp(
                        #     (i["attributes"]["last_edited_date"]) / 1000
                        # )
                        actunidadcontruccionfechedit = datetime.fromtimestamp(
                            1699032318
                        )
                        # actunidadcontruccionfechcrea = datetime.fromtimestamp(
                        #     (i["attributes"]["created_date"]) / 1000
                        # )
                        actunidadcontruccionfechcrea = datetime.fromtimestamp(
                            1699032318
                        )
                        # actunidadcontruccionusucre = (
                        #     i["attributes"]["created_user"]
                        #     if i["attributes"]["created_user"] != None
                        #     and i["attributes"]["created_user"] != "null"
                        #     else "No registra"
                        # )
                        actunidadcontruccionusucre = "usuario"
                        # # # # # # # # # # # # # # # # # # # # # # #            C A L I F I C A C I O N E S                 # # # # # # # # # # # # # # # # # # # # # # # #

                        # No convencional
                        anexotipo_id = (
                            i["attributes"]["act_tipo_anexo"] + 1
                            if i["attributes"]["act_tipo_anexo"]
                            else None
                        )

                        if anexotipo_id:
                            match anexotipo_id -1:
                                case 7|11|15|35|42|50|59|64|72|76:
                                    actpuntaje = 20
                                case 3|6|10|14|21|25|28|31|34|38|41|45|49|55|58|62|68|71|75 :
                                    actpuntaje = 40
                                case 2|5|9|13|17|19|23|27|30|33|37|40|44|48|53|57|61|66|67|70|74:
                                    actpuntaje = 60
                                case 1|4|8|12|16|18|22|26|29|32|36|39|43|47|52|56|60|63|65|69|73:
                                    actpuntaje = 80
                                case 0:
                                    actpuntaje = 90
                                case 51:
                                    actpuntaje = 10
                                case 20|24|54:
                                    actpuntaje = 50
                                case _:
                                    actpuntaje = i["attributes"]["act_tipo_anexo"]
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
                        cocinas = [
                            cocina_tamaño_id,
                            cocina_enchapes_id,
                            cocina_mobiliario_id,
                        ]

                        # Usos
                        usoResidencial = i["attributes"][
                            "act_uso_construccin_residencial"
                        ]
                        usoComercial = i["attributes"]["act_uso_construccion_comercial"]
                        usoAnexo = i["attributes"]["act_uso_construccion_anexo"]
                        usoIndustrial = i["attributes"][
                            "act_uso_construccin_industrial"
                            # "act_uso_construccion_industrial"
                        ]  ### arboletes es diferente
                        usoInstitucional = i["attributes"]["act_uso_cons_institucional"]

                        actnumerounidadcons = (
                            i["attributes"]["no_construccion"]
                            if i["attributes"]["no_construccion"] != None
                            else 0
                        )

                        if (
                            usoResidencial
                            != None
                            # and usoAnexo == None
                            # and usoIndustrial == None
                            # and usoInstitucional == None
                            # and usoComercial == None
                        ):
                            tipo = "res"
                        elif (
                            # usoResidencial == None
                            # and usoAnexo == None
                            # and usoIndustrial == None
                            # and usoInstitucional == None
                            usoComercial != None
                            or usoIndustrial != None
                            or usoInstitucional != None
                        ):
                            tipo = "com"
                        # elif (
                        #     usoResidencial == None
                        #     and usoAnexo == None
                        #     and usoIndustrial != None
                        #     and usoInstitucional == None
                        #     and usoComercial == None
                        # ):
                        #     tipo = "com"  ## esto deberia ser industrial peros e trata como comercial
                        # elif (
                        #     usoResidencial == None
                        #     and usoAnexo == None
                        #     and usoIndustrial == None
                        #     and usoInstitucional != None
                        #     and usoComercial == None
                        # ):
                        #     tipo = "com"
                        else:
                            tipo = "res"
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
                            actunidadconstruccionobsestdig,actunidadconsgeo, actunidadconsgeoproj, actnumerounidadcons)\
                            VALUES ({},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},'{}',{},{},{},{},{},{},'{}','{}','{}','{}','{}','{}',{},'L','L','Sin Observaciones',False,'NULL','{}',ST_Transform(ST_GeomFromText('{}', 4326), 9377), {}) returning actunidadcontruccionid;".format(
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
                            actuniconsobservaciones,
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
                            polygonRings,
                            actnumerounidadcons,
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
                            # if uso:
                            usoSelect = "SELECT usoid FROM public.uso Where usoitfcode ={};".format(
                                uso
                            )

                            cur.execute(usoSelect)
                            response = cur.fetchone()
                            try:
                                usoIdCodigo = response[0]
                                # print(usoIdCodigo)
                                unidadUpdate = "UPDATE public.act_unidadconstruccion	SET usoid={}	WHERE actunidadcontruccionid={};".format(
                                    usoIdCodigo, actunidadcontruccionid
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
                                print("update uso saltado")
                                # pass
                        # update de todos los usos
                        if acttipoconstruccionid == 2:
                            updateUsoUnidad(usoAnexo)
                        elif acttipoconstruccionid == 1:
                            if usoid == 0:
                                updateUsoUnidad(usoResidencial)
                            elif usoid == 1 or usoid == 3:
                                if usoInstitucional:
                                    updateUsoUnidad(usoInstitucional)
                                elif usoComercial:
                                    updateUsoUnidad(usoComercial)
                            elif usoid == 2:
                                updateUsoUnidad(usoIndustrial)

                        # N O    C O N V E N C I O N A L
                        if (
                            acttipoconstruccionid == 2
                            # usoid == 4
                            and anexotipo_id
                            and actpuntaje
                        ):
                            # print("no convencional")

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
                            # and usoid != 4
                            and acttipoconstruccionid
                            == 1  # evitar que no convencionales entren en este if
                        ):
                            # print("convencional")
                            if usoid == 0:
                                ACT_tipo_calificacion_id = 1

                            elif usoid == 1 or usoid == 3:
                                ACT_tipo_calificacion_id = 3

                            elif usoid == 2:
                                ACT_tipo_calificacion_id = 2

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

                            def populateGrupo_Object(
                                groupArray, code, estado_conservacion, esBanoOCocina=False
                            ):
                                if estado_conservacion != None:
                                    if estado_conservacion < 0:
                                        return
                                puntajeCount = 0
                                puntajeTotalizado = 0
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

                                        # remover estado de conservacion si el tipo es comercial y estamos calificando baños o cocinas
                                        if tipo == "com" and esBanoOCocina:
                                            puntajeTotalizado = puntajeCount
                                        else:
                                            puntajeTotalizado = (
                                                puntajeCount + estadoConservacionPuntaje
                                            )

                                return puntajeTotalizado
                                # else:
                                #     return puntajeCount

                            estructuraTotal = populateGrupo_Object(
                                estructura, 1, estructura_estadoconservacion_id
                            )
                            acabadosTotal = populateGrupo_Object(
                                acabados, 2, acabados_estadoconservacion_id
                            )
                            bañosTotal = populateGrupo_Object(
                                baños, 3, baño_estadoConservacion_id, True
                            )
                            cocinasTotal = populateGrupo_Object(
                                cocinas, 4, cocina_estadoConservacion_id, True
                            )

                            totalCalificacion = sumNumericVariables(
                                cocinasTotal, bañosTotal, acabadosTotal, estructuraTotal
                            )

                            updateCalificacionTotal = "UPDATE public.act_califconvencional	SET acttotalcalificacion={}	WHERE actcalifconvencionalid={} returning actcalifconvencionalid;".format(
                                totalCalificacion, actcalifconvencionalid
                            )
                            cur.execute(updateCalificacionTotal)
                        # else:
                        #     print("me salte la calif")
                        conn.commit()

                        control.append(i)
                        # print(act_predioid)
                    else:
                        print(
                            "no se encontro el predio id del ph: ",
                            i["attributes"]["npn"],
                        )
                        continue

    print("unidadesen ph validas e insertadas: {}".format(unidadesInsertadas))


def updateFeaturestoDb():
    conn = get_db_connection()
    cur = conn.cursor()

    unidadConstruccionUrl = os.getenv("featureUnidadConstruccionQueryUrl")

    unidadConstruccionFeatures = getFeaturesFromPortal(
        unidadConstruccionUrl, generateToken(unidadConstruccionUrl)
    )

    impactoUnidadCalificacion(unidadConstruccionFeatures, cur, conn)


updateFeaturestoDb()
