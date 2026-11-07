import 'package:flutter/material.dart';

import '../../dominio/modelos/consentimiento.dart';
import '../comun/boton_asincrono.dart';
import '../comun/guia_visual.dart';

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
    final suave = Theme.of(context).colorScheme.onSurfaceVariant;
    return PantallaPaso(
      contenido: [
        const Encabezado(
          titulo: 'Consentimiento informado',
          texto:
              'Estudio universitario sobre seguridad de celulares: queremos saber si se puede '
              'detectar que otra persona usa tu teléfono mirando dónde, cuándo y qué app se '
              'abre. La app recoge datos en segundo plano durante 30 días. Participar es '
              'voluntario y puedes retirarte cuando quieras, sin dar explicaciones.',
        ),
        const SizedBox(height: 28),
        Text('Lo que nunca se recoge', style: estilos.titleMedium),
        const SizedBox(height: 8),
        Text(
          'El contenido de tus mensajes, correos, fotos o llamadas. Tus contraseñas, montos o '
          'movimientos de cuentas. Tu nombre, número, correo, contactos o IMEI. El nombre de '
          'apps fuera de una lista pública: se guardan como un código que no se puede revertir.',
          style: estilos.bodyMedium?.copyWith(color: suave),
        ),
        const SizedBox(height: 20),
        Text(
          'Con tus datos se construye un perfil de tu comportamiento: a qué hora sueles usar '
          'qué y en qué lugares paras habitualmente. Es lo que el estudio mide.',
          style: estilos.bodyMedium,
        ),
        const SizedBox(height: 28),
        Text('Marca solo lo que aceptas', style: estilos.titleMedium),
        const SizedBox(height: 4),
        for (final tipo in TipoConsentimiento.values)
          CheckboxListTile(
            key: Key('consentimiento_${tipo.codigo}'),
            controlAffinity: ListTileControlAffinity.leading,
            value: _marcados.contains(tipo),
            title: Text(tipo.titulo),
            subtitle: Text(
              tipo.obligatorio
                  ? '${tipo.descripcion} Sin esto no se puede participar.'
                  : tipo.descripcion,
            ),
            onChanged: (v) => setState(() => v! ? _marcados.add(tipo) : _marcados.remove(tipo)),
          ),
        const Padding(padding: EdgeInsets.symmetric(vertical: 16), child: Divider()),
        CheckboxListTile(
          key: const Key('declaracion'),
          controlAffinity: ListTileControlAffinity.leading,
          value: _declara,
          title: const Text('Declaro que'),
          subtitle: const Text(
            'Tengo 18 años o más, el celular es mío y no lo comparto, leí el consentimiento, '
            'sé que se construye un perfil de mi comportamiento y que puedo retirarme '
            'cuando quiera.',
          ),
          onChanged: (v) => setState(() => _declara = v!),
        ),
        const SizedBox(height: 12),
        Text('Versión $versionConsentimiento', style: estilos.bodySmall?.copyWith(color: suave)),
      ],
      acciones: [
        BotonAsincrono(
          texto: 'Aceptar',
          alPresionar: _puedeAceptar ? () => widget.alAceptar(Set.of(_marcados)) : null,
        ),
      ],
    );
  }
}
