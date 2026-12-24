"""
Palabras escritas a mano que completan los diccionarios:

- PALABRAS: se usan en español de México y no están ni en Hunspell ni en LanguageTool
  («podcast», «purépecha», «suadero», «posverdad»). No se marcan.
- NOMBRES_MUY_CONOCIDOS: países, capitales, estados y ciudades de México, nombres de pila y
  apellidos frecuentes. Sirven para reconocer sus erratas («Guadalajra» → «Guadalajara») sin
  marcar los nombres que no se conocen.
- CON_MAYUSCULA: sustantivos comunes que también son instituciones, épocas, lugares o fiestas y
  entonces llevan mayúscula («el Parlamento», «el Renacimiento», «el Pacífico»).
"""


def _conjunto(texto: str) -> frozenset[str]:
    return frozenset(texto.split())


PALABRAS = _conjunto("""
podcast podcasts podcaster podcasters blazer blazers crossfit running runner runners spinning trench hipster hipsters
regueton trap remix remixes trailer trailers spoiler spoilers sitcom sitcoms tokens crowdfunding ecommerce crush
stalkear stalkeo stalker stalkers cringe nerd nerds geek geeks cosplay cosplayer cosplayers logout netbook netbooks
coworking selfie selfies gays sashimi matcha cheesecake hotcake hotcakes muffin muffins hotdog hotdogs catsup
smoothie smoothies espresso frappé frappés keto detox chela chelas chambear chambeó chambeando güerito güerita
güeritos güeritas cochinita carnitas pasilla entomatadas xoconostle xoconostles romeritos cempoalxóchitl metrobús
metrobuses nixtamalizado nixtamalizada estelarizar estelarizó estelarizado estelarizada estelarizados estelarizadas
estelariza estelarizan elotería eloterías gandalla gandallas huachicol huachicolero huachicoleros huachicoleo
levantón levantones priista priistas panista panistas perredista perredistas morenista morenistas petista petistas
emecista emecistas neozapatista neozapatistas sudcaliforniano sudcaliforniana sudcalifornianos tijuanense tijuanenses
purépecha purépechas tzotzil tzotziles tzeltal tzeltales huichol huicholes huichola mazahua mazahuas chinanteco
chinantecos chinanteca tojolabal tojolabales xoloitzcuintle xoloitzcuintles xoloescuintle geolocalizar emprendedurismo
heteronormativo heteronormativa heteronormatividad poliamor poliamoroso poliamorosa megadatos proteómica transcriptoma
inmunocomprometido inmunocomprometida inmunocomprometidos vacunatorio vacunatorios posverdad gentrificar gentrificado
gentrificada gentrificados uberización decolonial decoloniales descolonial descoloniales nomofobia procrastinador
procrastinadora procrastinadores precargado precargada precargados refactorizar refactorización agronegocio agronegocios
nearshoring exsecretario exsecretaria skater skaters patineto patinetos ultramaratón ultramaratones rappel snorkelear
cénit jerseys penalty penaltis ampáyers cácher pitcher pitchers poquitito poquitita tantito tantita tantitos nadita
todito todita toditos toditas mija mijo mijos mijas carnalito vato vatos morrito morrita morritos chamaquito chamaquita
chamaquitos bisteces pay pays suadero discada dobladita dobladitas picadita picaditas chamoy chamoyada chamoyadas
amiguete amiguetes gurú reúma líbero líberos púlsar púlsares samurái samuráis legato ukelele ukeleles klingon
kaleidoscopio grecobudismo grecobudista topping toppings vapear vapeo vapeador vapeadores vapeadora wéstern
teletón maratonear streamear streameó tiktok youtube videocharla videocolumna videomensaje videovigilancia
subsecretaría subsecretarías exfuncionario exfuncionarios exfuncionaria expresidenta exministra excandidato
excandidata exrector exprocurador exfiscal exdiputado exdiputada exsenador exsenadora extitular
autolavado autolavados estética taquiza taquizas parrillada parrilladas cenaduría cenadurías pozolería pozolerías
birriería birrierías marisquería marisquerías panadería tlapalero refaccionaria refaccionarias vulcanizadora
vulcanizadoras gasera gaseras verificentro verificentros paradero microbusero microbuseros combi combis mototaxi
mototaxis bicitaxi bicitaxis cablebús trolebús ecobici tenencia predial derechohabiente derechohabientes
cuentahabiente cuentahabientes tarjetahabiente tarjetahabientes causahabiente causahabientes damnificado
tianguis tianguista tianguistas tlayuda tlayudas mixiote mixiotes huarache huaraches sope sopes mangonada mangonadas
guajolota guajolotas queca quecas tecito tecitos achicopalar achicopalarse achicopalado achicopalada achicopalados
achicopaladas achicopales achicopaló achicopala achicopalan achicopalo achicopale apapachar apapacho apapacha apapachan
apapaché apapachó apapacharon apapachaba apapachaban apapache apapachen apapachado apapachada apapachados apapachando
engentado engentada engentados engentadas engentarse engentarme engento engenté encimoso encimosa encimosos encimosas
checador checadora checadores checadoras franelero franeleros sonidero sonideros sonidera sonideras talachero talacheros
talacha talachas teporocho teporochos teporocha carnala carnalas cuata cuatas ñero ñera ñeros ñeras ruca rucas cheve
cheves boiler boilers valet chípil chipil chípiles chismógrafo chismógrafos híjole épale újule ajúa guácala guacala wey
weyes secu plomera plomeras balconería balconerías destapacaños merthiolate moche moches afore afores apostille apostilles
ahuautle antrear antrero antrera antreros axayácatl birriamen bóxers catorrazo catorrazos chicharrines chimichanga
chimichangas chocoflán cotija desmadroso desmadrosa desmadrosos encajuelado encajuelada encajuelados encobijado encobijada
encobijados enmuinado enmuinada entomatado fut gubernatura gubernaturas golpiza golpizas huachinango huachinangos maquinita
maquinitas marchanta marchantas marlin matatena orejona orejonas palapa palapas pants piquín ponchar poncharse ponchado
ponchada ponchados ponchadas poncha ponchan ponchó poncharon quihubo quihúbole quiúbo quiubo regañiza regañizas robalo robalos
síndica síndicas tines tupper tuppers toper topers vacacionar vacaciona vacacionan vacacionó vacacionaron vacacionando zape
zapes ate ates chequé
""")

NOMBRES_DE_PILA = _conjunto("""
Aarón Abel Abigail Abraham Abril Adán Adela Adrián Adriana Agustín Agustina Aída Alan Alberto Alejandra Alejandro Alexis
Alfonso Alfredo Alicia Alma Alonso Álvaro Amalia Amanda Ana Andrea Andrés Ángel Ángela Ángeles Angélica Antonia Antonio
Araceli Ariadna Ariel Armando Arturo Augusto Aurelio Aurora Axel Beatriz Benito Benjamín Bernardo Berta Bertha Blanca
Brandon Brenda Bruno Camila Camilo Carla Carlos Carmen Carolina Catalina Cecilia César Claudia Clara Concepción
Constanza Consuelo Cristina Cristian Cristóbal Cynthia Damián Daniel Daniela Danilo Darío David Débora Delia Diana Diego
Dolores Domingo Edgar Édgar Eduardo Efraín Elena Elisa Elías Elizabeth Eloísa Elsa Elvira Emilia Emiliano Emilio Emma
Enrique Erick Erika Ernesto Esmeralda Esperanza Esteban Estela Esther Ester Eugenia Eugenio Eva Evelyn Ezequiel Fabián
Fabiola Fátima Federico Felipe Félix Fernanda Fernando Fidel Flor Francisca Francisco Gabriel Gabriela Genaro Gerardo
Germán Gilberto Gisela Gloria Gonzalo Graciela Gregorio Guadalupe Guillermina Guillermo Gustavo Héctor Heriberto Hilda
Horacio Hugo Humberto Ignacio Imelda Inés Irene Iris Irma Isaac Isabel Isabella Isaías Ismael Iván Ivonne Jacinto Jacobo
Jaime Javier Jazmín Jennifer Jéssica Jessica Jesús Jimena Ximena Joaquín Joel Jonathan Jorge José Josefina Josué Juan
Juana Judith Julia Julián Juliana Julieta Julio Karen Karina Karla Kevin Laura Leandro Leonardo Leonel Leonor Leopoldo
Leticia Lidia Lilia Liliana Lorena Lorenzo Lourdes Lucas Lucía Luciano Lucrecia Luis Luisa Luz Magdalena Manuel Manuela
Marcela Marcelo Marco Marcos Margarita María Mariana Mariano Maribel Maricela Mario Marina Marisol Marta Martha Martín
Mateo Matías Matilde Mauricio Maximino Mayra Melissa Mercedes Miguel Miranda Miriam Moisés Mónica Montserrat Nadia Nancy
Natalia Nicolás Noé Noemí Nora Norberto Norma Octavio Ofelia Olga Oliver Olivia Omar Óscar Osvaldo Pablo Paloma Pamela
Paola Patricia Patricio Paula Paulina Pedro Perla Pilar Rafael Ramiro Ramón Raquel Raúl Rebeca Regina Renata René Ricardo
Rita Roberta Roberto Rocío Rodolfo Rodrigo Rogelio Romina Rosa Rosalía Rosario Rosaura Rubén Salomón Salvador Samuel
Sandra Santiago Sara Saúl Sebastián Sergio Silvia Simón Sofía Sonia Susana Tamara Tania Teodoro Teresa Tomás Valentina
Valeria Vanessa Verónica Vicente Víctor Victoria Violeta Virginia Viviana Wendy Yadira Yolanda Zoé
Pepe Paco Lupe Lupita Memo Beto Nacho Toño Chuy Quique Kike Lalo Pancho Paty Vero Dani Gaby Lety Lucy Mari Juanito
Pedrito Anita Carlitos Luisito Rosita Panchito Miguelito Tomasito Manolo Lola Nico Santi Mati Sofi Vale Majo Rafa Nando
""")

# Solo para reconocer a quién se le habla («Tom, ven»): sus erratas no se corrigen
NOMBRES_DE_PILA_EXTRANJEROS = _conjunto("""
Tom Mary John Jack Peter Mike Bob Bill George Charlie Harry Emily Alice Anna Betty Jane Jim Kate Nick Paul Sam Susan
Michael David James Robert William Richard Joseph Thomas Charles Christopher Matthew Anthony Steven Andrew Kenneth Ken
Joshua Brian Edward Ronald Timothy Jason Jeffrey Ryan Eric Stephen Justin Scott Frank Gregory Raymond Dennis Jerry Tyler
Henry Douglas Adam Nathan Zachary Kyle Walter Ethan Jeremy Keith Roger Terry Sean Lawrence Jesse Bryan Billy Bruce Roy
Ralph Eugene Louis Philip Bobby Johnny Jimmy Tommy Linda Barbara Sarah Karen Nancy Lisa Margaret Sandra Ashley Donna
Carol Michelle Amanda Melissa Deborah Stephanie Rebecca Cynthia Kathleen Amy Shirley Angela Helen Brenda Nicole
Samantha Katherine Emma Ruth Christine Catherine Rachel Carolyn Janet Heather Joyce Megan Cheryl Hannah Jacqueline
Pierre Jean Marie Giovanni Luca Hans Klaus Ivan Boris Taro Hanako Yumi
""")

NOMBRES_MUY_CONOCIDOS = _conjunto("""
Afganistán Albania Alemania Andorra Angola Arabia Argelia Argentina Armenia Australia Austria Azerbaiyán Bahamas
Bangladés Barbados Baréin Bélgica Belice Bielorrusia Birmania Bolivia Bosnia Botsuana Brasil Bulgaria Burundi Bután
Camboya Camerún Canadá Catar Qatar Chad Chile China Chipre Colombia Corea Croacia Cuba Dinamarca Dominica Ecuador
Egipto Salvador Eritrea Escocia Eslovaquia Eslovenia España Estonia Etiopía Filipinas Finlandia Francia Gabón Gambia
Georgia Ghana Granada Grecia Guatemala Guyana Guinea Haití Honduras Hungría India Indonesia Inglaterra Irak Irán Irlanda
Islandia Israel Italia Jamaica Japón Jordania Kazajistán Kenia Kosovo Kuwait Laos Letonia Líbano Liberia Libia Lituania
Luxemburgo Macedonia Madagascar Malasia Malaui Maldivas Malí Malta Marruecos Mauritania México Moldavia Mónaco Mongolia
Montenegro Mozambique Namibia Nepal Nicaragua Níger Nigeria Noruega Omán Holanda Pakistán Palestina Panamá Paraguay
Perú Persia Polonia Portugal Ruanda Rumanía Rumania Rusia Senegal Serbia Singapur Siria Somalia Sudáfrica Sudán Suecia
Suiza Surinam Tailandia Taiwán Tanzania Tayikistán Túnez Turquía Ucrania Uganda Uruguay Uzbekistán Venezuela Vietnam
Yemen Yugoslavia Zambia Zimbabue
Europa América Asia África Oceanía Antártida Atlántico Pacífico Mediterráneo Caribe Centroamérica Sudamérica
Latinoamérica Norteamérica Iberoamérica Hispanoamérica Mesoamérica Amazonas Andes Pirineos Himalaya Sahara Ganges Nilo
Ámsterdam Atenas Bagdad Bangkok Barcelona Berlín Bogotá Bruselas Bucarest Budapest Caracas Copenhague Damasco Dublín
Estambul Estocolmo Florencia Ginebra Hamburgo Helsinki Jerusalén Johannesburgo Kabul Kiev Lima Lisboa Liverpool Londres
Madrid Managua Manchester Manila Marsella Melbourne Milán Montevideo Montreal Moscú Múnich Nápoles Oslo París Pekín Praga
Quito Roma Santiago Sevilla Shanghái Sídney Tokio Toronto Turín Valencia Varsovia Venecia Viena Washington Zaragoza
Zúrich Bilbao Málaga Córdoba Salamanca Toledo Murcia Galicia Cataluña Andalucía Asturias Navarra Aragón Castilla
Extremadura Palau Medellín Cartagena Cusco Arequipa Guayaquil Asunción Mendoza Rosario Valparaíso Tegucigalpa
Houston Chicago Miami Boston Filadelfia Dallas California Texas Arizona Florida Nevada Colorado Carolina Virginia
Pensilvania Hollywood Manhattan Brooklyn Denver Seattle Detroit Phoenix Atlanta Orlando
Aguascalientes Campeche Chiapas Chihuahua Coahuila Colima Durango Guanajuato Guerrero Hidalgo Jalisco Michoacán Morelos
Nayarit Oaxaca Puebla Querétaro Sinaloa Sonora Tabasco Tamaulipas Tlaxcala Veracruz Yucatán Zacatecas
Acapulco Cancún Celaya Chalco Chapala Chapultepec Chetumal Cholula Coacalco Coatzacoalcos Cozumel Coyoacán Cuautitlán
Cuautla Cuernavaca Culiacán Ecatepec Ensenada Guadalajara Hermosillo Huatulco Irapuato Iztapalapa Ixtapaluca Juárez
Jiutepec León Manzanillo Matamoros Mazatlán Mérida Mexicali Minatitlán Monclova Monterrey Morelia Naucalpan
Nezahualcóyotl Nogales Orizaba Pachuca Pátzcuaro Playa Reynosa Saltillo Tampico Tapachula Taxco Tehuacán Tehuantepec
Teotihuacán Tenochtitlan Tepic Tepito Tepoztlán Texcoco Tijuana Tlalnepantla Tlalpan Tlaquepaque Toluca Torreón Tulum
Uruapan Uxmal Palenque Xalapa Xochimilco Zapopan Zihuatanejo Popocatépetl Iztaccíhuatl Azcapotzalco Tlatelolco
Linux Ubuntu Bellavista Insurgentes Reforma Garibaldi Euskadi Antioquia Vladimir Vladímir Pompeya Persépolis Troya Cartago Esparta
Mesopotamia Babilonia Macedonia Jerusalén Belén Nazaret Galilea Judea Nínive Alejandría Constantinopla Bizancio
Cuauhtémoc Moctezuma Malinche Quetzalcóatl Tláloc Huitzilopochtli Coatlicue Hernán Zapata Villa Madero Carranza Obregón
Calles Cárdenas Porfirio Maximiliano Carlota Iturbide Allende Aldama Josefa Morelos Hidalgo Juárez Frida Kahlo Diego
Rivera Orozco Siqueiros Octavio Rulfo Cantinflas
Acosta Aguilar Aguirre Alarcón Alcántara Almaraz Alvarado Álvarez Arellano Arias Arriaga Ávila Avilés Ayala Báez
Ballesteros Bautista Becerra Beltrán Benítez Bermúdez Bernal Blanco Bravo Bustamante Caballero Cabrera Calderón Camacho
Campos Cano Carrillo Castañeda Castellanos Castillo Castro Cervantes Chávez Cisneros Contreras Córdova Coronado Corona
Cortés Cortez Cruz Cuevas Delgado Díaz Domínguez Duarte Durán Enríquez Escalante Escobar Escobedo Espinosa Espinoza
Esquivel Estrada Félix Fernández Figueroa Flores Fuentes Galindo Gallardo Gallegos Galván Gálvez Garcés García Garza
Gómez González Guerra Guerrero Gutiérrez Guzmán Hernández Herrera Huerta Ibáñez Ibarra Jiménez Lara Leyva Lozano López
Lugo Luna Macías Maldonado Márquez Martínez Medina Mejía Meléndez Melgar Méndez Mendoza Meza Miranda Molina Montes Montoya
Mora Morales Moreno Montenegro Muñoz Murillo Nava Navarrete Navarro Núñez Ochoa Ojeda Olivares Olvera Orozco Ortega Ortiz
Osorio Pacheco Padilla Palacios Paredes Parra Pérez Peña Pineda Ponce Quintana Quintero Quiroz Ramírez Ramos Rangel
Reyes Reyna Ríos Rivas Rivera Robles Rocha Rodríguez Rojas Romero Rosales Rosas Rubio Ruiz Salas Salazar Salcedo Saldaña
Salgado Salinas Sánchez Sandoval Santana Santos Segura Serrano Sierra Silva Solís Solano Soria Soto Suárez Tapia Téllez
Torres Trejo Treviño Trujillo Uribe Valdés Valdez Valdivia Valencia Valenzuela Valle Vargas Vázquez Vásquez Vega
Velasco Velázquez Vélez Vera Vidal Villa Villanueva Villalobos Villarreal Villegas Zamora Zapata Zaragoza Zavala Zepeda
Zúñiga
Jesucristo Cristo Moisés Mahoma Buda Aristóteles Platón Sócrates Shakespeare Cervantes Einstein Newton Galileo Darwin
Freud Marx Napoleón Hitler Stalin Lenin Picasso Beethoven Mozart Bach Gandhi Mandela Lincoln Obama Trump Biden Putin
Google Facebook Twitter Instagram YouTube WhatsApp Netflix Amazon Microsoft Windows Android Apple Samsung Spotify Uber
Walmart Telcel Pemex Televisa Bancomer Banamex Oxxo Bimbo Coppel Telmex
Navidad Internet Wikipedia Facebook
""") | NOMBRES_DE_PILA

CON_MAYUSCULA = _conjunto("""
Parlamento Cortes Ejecutivo Legislativo Judicial Hacienda Interior Exteriores Defensa Economía Educación Fomento Salud
Turismo Cultura Bienestar Gobernación Cancillería Alcaldía Cabildo Comuna Comunas Ayuntamientos Gabinete Agencia Bolsa
Bolsas Audiencia Supremo Constitucional Magistratura Monarquía Corona Reinos Comisaría Diputación Intendencia Prefectura
Contraloría Rectoría Sindicatura Embajada Consulado Catedral Basílica Templo Santuario Seminario Arzobispado Obispado
Diócesis Arquidiócesis Vaticano Curia Papado Inquisición Orden Cofradía Hermandad Sindicato Cámaras Colegio Liceo Ateneo
Conservatorio Filarmónica Sinfónica Orquesta Ópera Teatro Museo Palacio Castillo Alcázar Alhambra Ciudadela Fortaleza
Torre Coliseo Foro Capitolio Pentágono Zócalo Metro Metrobús Periférico Viaducto Autovía Autopista Circuito Glorieta
Alameda Malecón Estadio Monumental Partenón Acrópolis Panteón Hospital Academias Ministerios Secretarías Subsecretaría
Generalitat Lehendakaritza Ertzaintza Fiscal Defensor Procurador Contralor
Barroco Renacimiento Romanticismo Clasicismo Neoclasicismo Modernismo Manierismo Rococó Gótico Románico Vanguardias
Ilustración Restauración Transición Contrarreforma Conquista Reconquista Colonia Depresión Antigüedad Medievo Medioevo
Edad Prehistoria Historia Paleolítico Neolítico Mesolítico Mioceno Plioceno Pleistoceno Holoceno Eoceno Oligoceno
Paleoceno Jurásico Cretácico Cretáceo Triásico Cámbrico Devónico Pérmico Carbonífero Silúrico Ordovícico Precámbrico
Cuaternario Terciario Mesozoico Paleozoico Cenozoico Descubrimiento Holocausto Porfiriato Maximato Virreinato Cristiada
Entente Eje Aliados Armisticio Terror Directorio Convención Perestroika Concierto Liberación Resistencia Ocupación
Bronce Hierro Cobre
Hacedor Creador Padre Hijo Mesías Redentor Crucificado Providencia Naturaleza Biblia Evangelio Evangelios Escritura
Escrituras Corán Torá Salmos Génesis Éxodo Apocalipsis Cuaresma Pascua Pascuas Navidades Adviento Pentecostés Ramadán
Pasión Nacimiento Natividad Ascensión Anunciación Resurrección Trinidad Eucaristía Extremaunción Infierno Purgatorio
Paraíso Edén Cielo Diablo Demonio Satán Satanás Papa Pontífice Escolapios Jesuitas Franciscanos Dominicos Templarios
Concilio Cruzada Cruzadas Anticristo Muerte Destino Fortuna Verdad Belleza Razón Humanidad Altísimo Todopoderoso
Atlántico Pacífico Índico Ártico Antártico Mediterráneo Caribe Golfo Océano Cantábrico Levante Poniente Norte Sur Este
Oeste Oriente Occidente Noroeste Noreste Nordeste Sureste Sudeste Suroeste Sudoeste Centro Península Istmo Bajío
Altiplano Huasteca Pirineo Pirineos Cordillera Trópico Ecuador Canarias Baleares Indias Antillas Américas Continente
Cuenca Isla Islas Costa Bahía Estrecho Canal Meseta Pampa Mancha Rioja Meridiana Rambla Ensanche Desierto Delta
Carta Estatuto Tratado Convenio Presupuesto Presupuestos Plan Proposición Renta Sistema Concordato Pacto Informe
Declaración Resolución
Mundial Mundiales Copa Supercopa Recopa Eurocopa Olimpiada Olimpiadas Juegos Vuelta Giro Trofeo Premio Premios Balón Bota
Apertura Clausura Selección Real Deportivo Atlético Atleti Celta Alavés Betis Rayo Racing Estudiantes Joventut Ligas
Rayados Tigres Pumas Chivas Santos Diablos Toros Gallos Bravos Rayadas Mundialito
Obertura Literatura Anarquía Plata Consumo Refugiados Aves
Exposición Bienal Feria Trayectoria Quince Doce Siete Cangrejo Osa Vía Emperador Rey Reina Príncipe Espectador Capricho
Rock Nochebuena Nochevieja Halloween Oscar Nobel Terremoto Celestina Calle Web Red Nube
Universo Marcha Movimiento Frente Bloque Brigada Batallón Regimiento Comando Cuartel Legión
""")

# Nombres de obras: tras ellos la mayúscula es de un título («la película El aviador»)
OBRAS = _conjunto("""
película películas filme filmes cinta cintas largometraje cortometraje documental comedia comedias drama dramas tragedia
tragedias sátira thriller western musical ópera óperas zarzuela zarzuelas ballet ballets sinfonía cantata oratorio
sonata vals pantomima obra obras libro libros novela novelas cuento cuentos relato relatos poema poemas poemario ensayo
ensayos saga trilogía tetralogía colección antología cuadro cuadros pintura pinturas lienzo fresco mosaico escultura
esculturas relieve retablo grabado serie series telenovela telenovelas programa programas concurso canal cadena
revista revistas periódico periódicos diario diarios semanario suplemento columna blog podcast sección artículo
canción canciones tema temas sencillo sencillos single álbum álbumes disco discos balada bolero corrido himno
videojuego videojuegos juego título titulada titulado tituladas titulados llamada llamado llamadas llamados denominada
denominado conocida conocido apodada apodado barrio colonia calle avenida plaza rancho hacienda restaurante bar hotel
tienda cantina café fonda taquería sitio lugar grupo banda equipo cómic manga historieta personaje versión
""")
# Lemas de verbos que suelen llevar detrás el título de una obra («dirigió El gran pez»)
VERBOS_DE_OBRAS = _conjunto("""
componer escribir filmar dirigir publicar protagonizar hacer terminar incluir ser representar titular llamar leer ver
estrenar grabar lanzar producir sugerir cantar interpretar pintar editar rodar ganar tocar dibujar crear firmar
adaptar escuchar oír proyectar emitir presentar editar traducir reeditar versionar denominar apodar
""")

# Oficinas, cargos y materias que van con mayúscula en un membrete, una firma o el nombre de una
# dependencia («Jefe de Recursos Humanos», «Secretaría de Relaciones Exteriores», «Registro Civil»):
# ahí una errata sí se marca, aunque la palabra vaya con mayúscula
CARGOS_Y_OFICINAS = _conjunto("""
Académico Académica Académicos Administración Administrativo Administrativa Aeropuerto Alcaldía Ambiente Arquitectura Artes
Asociación Asuntos Auditoría Ayuntamiento Biblioteca Bienestar Biología Ciencias Civil Colegio Comercio Comisión Comité
Compras Comunicación Comunicaciones Consejo Constitución Consultoría Contabilidad Coordinación Coordinador Coordinadora
Crédito Cultura Defensa Delegación Departamento Deportes Derecho Derechos Desarrollo Dirección Director Directora
División Economía Educación Electoral Empresa Empresas Energía Enfermería Escolar Escolares Estadística Estudios
Exteriores Extensión Facultad Federación Federal Filosofía Finanzas Física Fiscalía Fundación Gerencia Gerente
Gobernación Gobierno Hacienda Historia Hospital Humanidades Humano Humanos Industria Industrial Informática Ingeniería
Ingeniero Ingeniera Instituto Interior Internacional Internacionales Investigación Investigaciones Jefatura Jefe Jefa
Jurídico Justicia Laboral Legal Letras Licenciado Licenciada Literatura Logística Mantenimiento Matemáticas Medicina
Médica Médico Mercadotecnia Mexicana Mexicano Ministerio Municipal Museo Nacional Nacionales Obras Oficial Oficina
Operaciones Organización Personal Planeación Policía Política Postgrado Posgrado Presidencia Presidente Presidenta
Procuraduría Producción Profesional Programa Programación Protección Proyectos Psicología Públicas Público Pública
Públicos Química Rectoría Recursos Registro Relaciones Residuos Responsable Salud Secretaría Secretario Secretaria
Seguridad Seguro Servicio Servicios Sindicato Sistemas Social Sociales Sociedad Subdirección Subdirector Subdirectora
Superior Técnico Técnica Tecnología Tecnologías Telecomunicaciones Titular Tesorería Trabajo Tránsito Transporte Transportes
Tribunal Turismo Universidad Universitario Universitaria Ventas Vinculación Vivienda Zona
Láctea Vía Muertos Reyes Nochebuena Nochevieja Navidad Tierra
""")
