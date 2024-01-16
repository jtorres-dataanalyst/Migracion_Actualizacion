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


def impactoConstruccionPh(construccionFeatures, cur, conn):
    construccionesInsertadas = 0
    
    for construccion in construccionFeatures:

        esPH = construccion["attributes"]["npn_22"][-1] == '9'
        npnTerreno = construccion["attributes"]["npn_22"] + "0" * 8

        # print( construccion["attributes"]["npn_22"][-1])
        if esPH:
            
            selectPredio = "select actpredioid from act_terreno at2 where at2.actnumeropredial  = '{}'".format(
                npnTerreno
            )
            # print(selectPredio)
            cur.execute(selectPredio)
            predioExiste = cur.fetchone()
            

            if predioExiste:
                predioId = predioExiste[0]
                actnumeropisos = (
                    construccion["attributes"]["act_nume_3"]
                    if construccion["attributes"]["act_nume_3"] != "null"
                    and construccion["attributes"]["act_nume_3"] != None
                    else 0
                )
                actnumerosotanos = (
                    construccion["attributes"]["act_numero"]
                    if construccion["attributes"]["act_numero"] != "null"
                    and construccion["attributes"]["act_numero"] != None
                    else 0
                )
                actnumeromezani = (
                    construccion["attributes"]["act_nume_1"]
                    if construccion["attributes"]["act_nume_1"] != "null"
                    and construccion["attributes"]["act_nume_1"] != None
                    else 0
                )
                actnumerosemisotanos = (
                    construccion["attributes"]["act_nume_2"]
                    if construccion["attributes"]["act_nume_2"] != "null"
                    and construccion["attributes"]["act_nume_2"] != None
                    else 0
                )
                actanoconstruccion = (
                    construccion["attributes"]["act_anio_c"]
                    if construccion["attributes"]["act_anio_c"] != "null"
                    and construccion["attributes"]["act_anio_c"] != None
                    else 0
                )
                actavaluoconstruccion = (
                    construccion["attributes"]["act_avaluo"]
                    if construccion["attributes"]["act_avaluo"] != "null"
                    and construccion["attributes"]["act_avaluo"] != None
                    else 0
                )
                actareaplanoconstruccion = (
                    construccion["attributes"]["act_area_p"]
                    if construccion["attributes"]["act_area_p"] != "null"
                    and construccion["attributes"]["act_area_p"] != None
                    else 0
                )
                actconaltura = (
                    construccion["attributes"]["act_altura"]
                    if construccion["attributes"]["act_altura"] != "null"
                    and construccion["attributes"]["act_altura"] != None
                    else 0
                )
                actconobservaciones = (
                    construccion["attributes"]["act_observ"][0:100].replace("'", "")
                    if construccion["attributes"]["act_observ"] != "null"
                    and construccion["attributes"]["act_observ"] != None
                    else "Sin observaciones"
                )
                actareadigitalconstruccion = (
                    construccion["attributes"]["SHAPE__Area"]
                    if construccion["attributes"]["SHAPE__Area"] != "null"
                    and construccion["attributes"]["SHAPE__Area"] != None
                    else 0
                )

                act_pkconstruccion = (
                    construccion["attributes"]["pk_construcciones"]
                    if construccion["attributes"]["pk_construcciones"] != "null"
                    and construccion["attributes"]["pk_construcciones"] != None
                    else 0
                )

                actconstruccionipmod = "usuario"

                actconstruccionfechmod = datetime.fromtimestamp(1699032318)

                actconstruccionusumod = "usuario"

                actconstruccionipcre = "usuario"

                actconstruccionfechcre = datetime.fromtimestamp(1699032318)

                actconstruccionusucre = "usuario"

                actnumeroconstruccion = (
                    construccion["attributes"]["no_construccion"]
                    if construccion["attributes"]["no_construccion"] != "null"
                    and construccion["attributes"]["no_construccion"] != None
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

                insertConstruccion = "INSERT INTO public.act_construccion (actpredioid,actidentificador,actnumeropisos,actnumerosotanos,\
                    actnumeromezani,actnumerosemisotanos,actanoconstruccion,actavaluoconstruccion,actareaplanoconstruccion,actareadigitalconstruccion,\
                    actconaltura,actconobservaciones,actusuacrea,actconstruccionipmod,actconstruccionfechmod,actconstruccionusumod,actconstruccionipcre,\
                    actconstruccionfechcre,actconstruccionusucre,act_pkconstruccion,actconstruccionestdig,actconstrucciondig,actconstruccionobsrec,actconstruccionestrec,\
                    actconstruccionobsestdig,actconstrucciongeo, actconstrucciongeoproj, actnumeroconstruccion)\
                    VALUES ({},'{}',{},{},{},{},{},{},{},{},{},'{}',{},'{}','{}','{}','{}','{}','{}','{}','L',False,'Sin Observaciones','F','Sin Observaciones','{}',ST_Transform(ST_GeomFromText('{}', 4326), 9377), {}) RETURNING act_pkconstruccion, actpredioid;".format(
                    predioId,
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
                    actconobservaciones[:99],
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
                    polygonRingsV,
                    actnumeroconstruccion,
                )

                try:
                    cur.execute(insertConstruccion)
                    # print('inserte una construccion')
                    construccionesInsertadas += 1
                except Exception as e:
                    print(
                        "Error en el Insert a la tabla Construcción con la sentencia: {}".format(
                            insertConstruccion
                        ),
                        e,
                    )

    print("construcciones de ph insert :{}".format(construccionesInsertadas))


def updateFeaturestoDb():
    conn = get_db_connection()
    cur = conn.cursor()

    construccionUrl = os.getenv("featureConstruccionQueryUrl")

    construccionFeatures = getFeaturesFromPortal(
        construccionUrl, generateToken(construccionUrl)
    )

    impactoConstruccionPh(construccionFeatures, cur, conn)


updateFeaturestoDb()
