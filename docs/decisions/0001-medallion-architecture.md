# ADR 0001: Medallion architecture (bronze / silver / gold)

## Context
(Pse na duhen shtresa: burime të ndryshme, njësi të ndryshme, vlera që mungojnë.)

## Decision
Raw data is stored as received (bronze), cleaned and validated (silver), then modeled for analytics (gold).

## Consequences
(Çfarë fitojmë dhe çfarë kostoje ka: më shumë tabela, por riprodhueshmëri dhe gjurmueshmëri.)
