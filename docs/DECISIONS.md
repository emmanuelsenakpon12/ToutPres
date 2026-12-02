# Décisions prises en autonomie

| Date | Décision | Motif / conséquence |
|---|---|---|
| 2026-12-02 | Conserver les deux visuels présents à la racine sans les intégrer comme ressources d'interface. | Leur provenance, les droits sur les photos et leur résolution par écran ne sont pas documentés ; le brief interdit les images générées et prévoit de vraies photos autorisées. |
| 2026-12-02 | Utiliser l'architecture et la pile technique imposées par le brief, plutôt que les technologies alternatives suggérées par les images. | Le cahier des charges textuel est la source de vérité. |
| 2026-12-02 | Ne réaliser aucun appel réel SMS ou Mobile Money ; garder des adaptateurs console/mock. | Exigence explicite et absence de comptes/contrats ; éviter toute transaction réelle ou exposition de secrets. |
| 2026-12-02 | Traiter le « séquestre » comme une simulation de grand livre dans le MVP local, et bloquer son activation réelle jusqu'à validation juridique et partenaire habilité. | Le modèle de détention de fonds pour compte de tiers présente des implications BCEAO/UEMOA qui ne peuvent être présumées conformes. |
| 2026-12-02 | Valeurs métier proposées : commission 10 %, 4 réponses gratuites par mois, auto-confirmation après 72 heures, lien de paiement expirant après 60 minutes, remboursement client après annulation avec 10 % de frais de gestion. | Valeurs explicitement proposées dans le brief ; elles restent configurables et, pour les frais, soumises à validation juridique/produit. |
| 2026-12-02 | Limiter la première validation géographique à Cotonou, Abomey-Calavi et Porto-Novo, sans exclure les autres localités du modèle. | Favorise la densité du marché initial tout en gardant la couverture géographique extensible. Les limites exactes restent à valider sur le terrain. |
| 2026-12-02 | Démarrer avec des catégories éditoriales modifiables depuis l'administration, et le français comme seule langue d'interface. | Conforme au public et à la langue demandés ; facilite la modération et le lancement. |
| 2026-12-02 | Pour les notifications, utiliser un adaptateur et enregistrer les événements en base avant l'envoi. | Le réseau peut être intermittent ; l'enregistrement permet une relance ultérieure sans considérer l'envoi comme garanti. |
| 2026-12-02 | Exclure `mobile/dist` du programme TypeScript et garder TypeScript 5.9.x jusqu'à la validation sur l'environnement supporté. | Le build web générait des bundles JavaScript que `tsc` incluait à cause de `allowJs`, provoquant un débordement de pile. La compilation stricte passe après exclusion des sorties générées ; confirmer la chaîne sur Node 24, version compatible Expo/React Native. |

Les décisions indiquées comme propositions ou soumises à validation ne valent pas conseil juridique ni engagement commercial.
