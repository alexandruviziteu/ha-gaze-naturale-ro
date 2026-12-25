# Gaze naturale România

Integrare pentru Home Assistant care calculează **local** consumul de gaze (m³ și kWh) și un **cost estimat** din indexurile pe care le introduci tu. Funcționează cu orice furnizor din România: nu se conectează la niciun portal, nu cere cont și nu trimite date nicăieri.

> **Costul este o estimare, nu o factură.** Formula a fost calibrată pe o factură Engie; alți furnizori pot include tarife sau taxe pe care integrarea nu le cunoaște (transport, distribuție, acciză, abonament). Compară cu factura ta și ajustează prețul pe kWh dacă vrei o apropiere mai bună.

## Instalare

### HACS

1. HACS → meniul cu trei puncte → *Custom repositories*.
2. Adaugă `https://github.com/alexandruviziteu/ha-gaze-naturale-ro`, categoria *Integration*.
3. Instalează **Gaze naturale România** și repornește Home Assistant.

### Manual

Copiază `custom_components/gaze_naturale_ro` în `config/custom_components/` și repornește Home Assistant.

## Configurare

*Setări → Dispozitive și servicii → Adaugă integrare → Gaze naturale România.*

| Câmp | Ce înseamnă |
| --- | --- |
| Nume | Numele dispozitivului (ex. „Casa”). Poți adăuga mai multe contoare. |
| Preț fără TVA (lei/kWh) | Prețul gazelor de pe factură, fără TVA. |
| TVA (%) | Implicit 21. |

Ulterior, din **Configurare** (pe card-ul integrării):

- **TVA și fereastra de autocitire:** zilele din lună între care ți se cere indexul (implicit 25–29). Dacă ultima zi e înaintea primei (ex. 28–3), fereastra trece peste sfârșitul lunii.
- **Adaugă sau schimbă un preț pe perioadă:** furnizorii schimbă prețul în timp. Fiecare rând are o dată de start și un preț fără TVA; o zi folosește ultimul rând cu start mai mic sau egal cu ea. Zilele dinaintea primului rând folosesc primul rând. Dacă adaugi o dată care există deja, se schimbă prețul acelui rând.
- **Șterge prețuri:** trebuie să rămână cel puțin un rând.

## Cum se folosește

1. Completează **Index vechi** și **Data indexului vechi** (de pe ultima factură; indexul se scrie fără punctul de mii: `3.239` din factură înseamnă `3239` m³).
2. Când citești contorul, completează **Index nou** și **Data indexului nou**.
3. **Putere calorifică (PCS)** are valoarea implicită 10,830 kWh/m³; modific-o dacă factura ta are alta.
4. La următoarea perioadă apasă **Închide perioada**: indexul și data noi devin vechi, iar cele noi rămân ca să le actualizezi.

Zilele perioadei se numără inclusiv ambele capete (30.10 – 03.12 = 35 de zile). Dacă indexul nou e mai mic decât cel vechi, sau lipsește un index sau o dată, rezultatele rămân *necunoscut* (nu se corectează automat la 0).

## Entități

| Entitate | Tip | Descriere |
| --- | --- | --- |
| Index vechi, Index nou | număr (m³) | Până la 3 zecimale. |
| Data indexului vechi, Data indexului nou | dată | |
| Putere calorifică (PCS) | număr (kWh/m³) | Implicit 10,830. |
| Închide perioada | buton | Mută indexul și data noi în cele vechi. |
| Consum (m³), Consum (kWh) | senzor | |
| Cost estimat fără TVA, Cost estimat cu TVA | senzor (RON) | Atributul `estimare` este `true`; `perioade` arată împărțirea pe prețuri. |
| Preț mediu fără TVA | senzor (RON/kWh) | Medie ponderată cu zilele. |
| Zile în perioadă | senzor | |
| Autocitire deschisă | senzor binar | Pornit în fereastra de autocitire. |

Versiunea 0.1 nu oferă un senzor de index pentru panoul *Energie*.

## Confidențialitate

Datele rămân în Home Assistant. Nu se fac cereri de rețea. În depozit și în teste se folosesc numai valori fictive.

## Eliminare

*Setări → Dispozitive și servicii → Gaze naturale România → meniul cu trei puncte → Șterge.* Valorile salvate ale intrării se șterg odată cu ea. Apoi poți elimina integrarea din HACS.

## Licență

MIT
