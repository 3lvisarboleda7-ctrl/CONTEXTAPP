import 'package:flutter/material.dart';

import '../core/entorno.dart';

void arrancar(Entorno entorno) {
  runApp(ContextApp(entorno: entorno));
}

class ContextApp extends StatelessWidget {
  const ContextApp({super.key, required this.entorno});

  final Entorno entorno;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'ContextApp',
      // La cinta "DEBUG" ocuparía la misma esquina que la cinta DEV.
      debugShowCheckedModeBanner: false,
      theme: ThemeData(colorScheme: .fromSeed(seedColor: Colors.indigo)),
      // La cinta DEV distingue las dos apps instaladas en el mismo celular.
      builder: (context, child) => entorno == Entorno.dev
          ? Banner(
              message: 'DEV',
              location: BannerLocation.topEnd,
              child: child!,
            )
          : child!,
      home: const Scaffold(body: Center(child: Text('ContextApp'))),
    );
  }
}
