import 'package:flutter/material.dart';

import '../../dominio/modelos/consentimiento.dart';
import '../comun/boton_asincrono.dart';

/// Consentimiento por tipo de dato (PLAN §6.3). Resume `docs/CONSENTIMIENTO.md`,
/// que el participante también recibe impreso; lo que se registra es la versión
/// de ese texto.
class ConsentimientoPantalla extends StatefulWidget {
  const ConsentimientoPantalla({super.key, required this.alAceptar});

  final Future<void> Function(Set<TipoConsentimiento> tipos) alAceptar;

  @override
  State<ConsentimientoPantalla> createState() => _ConsentimientoPantallaState();
}

class _ConsentimientoPantallaState extends State<ConsentimientoPantalla> {
  // Nada viene marcado: el consentimiento tiene que ser una acción del participante.
  final _marcados = <TipoConsentimiento>{};
  bool _declara = false;

  bool get _puedeAceptar => _declara && _marcados.contains(TipoConsentimiento.usoApps);

  @override
  Widget build(BuildContext context) {
    final estilos = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Consentimiento informado')),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Text('Versión $versionConsentimiento', style: estilos.labelMedium),
            const SizedBox(height: 12),
            const Text(
              'Estudio universitario sobre seguridad de celulares: queremos saber si se puede '
              'detectar que otra persona usa tu teléfono mirando dónde, cuándo y qué app se abre. '
              'La app recoge datos en segundo plano durante un mes. Participar es voluntario y '
              'puedes retirarte cuando quieras, sin dar explicaciones.',
            ),
            const SizedBox(height: 16),
            Text('Qué NO recoge, en ningún caso', style: estilos.titleSmall),
            const SizedBox(height: 4),
            const Text(
              '• El contenido de tus mensajes, correos, fotos ni llamadas.\n'
              '• Tus contraseñas, montos ni movimientos de tus cuentas.\n'
              '• Tu nombre, número, correo, contactos ni el IMEI.\n'
              '• El nombre de apps fuera de una lista pública: se guardan como un código '
              'que no se puede revertir.',
            ),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Text(
                  'Con tus datos se construye un perfil de tu comportamiento: a qué hora sueles '
                  'usar qué y en qué lugares paras habitualmente. Es lo que el estudio mide.',
                  style: estilos.bodyMedium?.copyWith(fontWeight: FontWeight.w600),
                ),
              ),
            ),
            const SizedBox(height: 16),
            Text('Marca solo lo que aceptas', style: estilos.titleSmall),
            for (final tipo in TipoConsentimiento.values)
              CheckboxListTile(
                key: Key('consentimiento_${tipo.codigo}'),
                contentPadding: EdgeInsets.zero,
                value: _marcados.contains(tipo),
                title: Text(tipo.titulo),
                subtitle: Text(
                  tipo.obligatorio
                      ? '${tipo.descripcion}\nSin esto no se puede participar.'
                      : tipo.descripcion,
                ),
                onChanged: (v) => setState(() => v! ? _marcados.add(tipo) : _marcados.remove(tipo)),
              ),
            const Divider(height: 32),
            CheckboxListTile(
              key: const Key('declaracion'),
              contentPadding: EdgeInsets.zero,
              value: _declara,
              title: const Text('Declaro que'),
              subtitle: const Text(
                'Tengo 18 años o más, el celular es mío y no lo comparto, leí el consentimiento, '
                'sé que se construye un perfil de mi comportamiento y que puedo retirarme '
                'cuando quiera.',
              ),
              onChanged: (v) => setState(() => _declara = v!),
            ),
            const SizedBox(height: 16),
            BotonAsincrono(
              texto: 'Aceptar',
              alPresionar: _puedeAceptar ? () => widget.alAceptar(Set.of(_marcados)) : null,
            ),
          ],
        ),
      ),
    );
  }
}
