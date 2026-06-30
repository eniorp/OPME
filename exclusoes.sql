ESSE ESCRIPT ESTÁ EM 3 PARTES

1) CRIA TABELAS TEMPORARIAS

CREATE TABLE kit_cirurgiasxmat_BKP AS
SELECT *
FROM kit_cirurgiasxmat
WHERE item_id IN (
    SELECT kci.id
    FROM kit_cirurgiasxitens kci
    JOIN tipo_proc_opmexkit tpk
      ON tpk.kit_id = kci.kit_id
    WHERE tpk.tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    )
);

CREATE TABLE kit_cirurgiasxitens_BKP AS

FROM kit_cirurgiasxitens
WHERE kit_id IN (
    SELECT kit_id
    FROM tipo_proc_opmexkit
    WHERE tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    )
);

CREATE TABLE tipo_proc_opmexkitxmarca_BKP AS
SELECT *
FROM tipo_proc_opmexkitxmarca
WHERE tipokit_id IN (
    SELECT id
    FROM tipo_proc_opmexkit
    WHERE tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    )
);

CREATE TABLE tipo_proc_opmexkit_BKP AS
SELECT *
FROM tipo_proc_opmexkit
WHERE tipo_id IN (
    1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
);

CREATE TABLE tipo_proc_opmexexame_BKP AS
SELECT *
FROM tipo_proc_opmexexame
WHERE tipo_id IN (
    1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
);

CREATE TABLE tipo_proc_opmexespec_BKP AS
SELECT *
FROM tipo_proc_opmexespec
WHERE tipo_id IN (
    1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
);

CREATE TABLE kit_cirurgias_BKP AS
SELECT *
FROM kit_cirurgias
WHERE id IN (
    SELECT kit_id
    FROM tipo_proc_opmexkit
    WHERE tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    )
);

CREATE TABLE tipo_proc_opme_BKP AS
SELECT *
FROM tipo_proc_opme
WHERE id IN (
    1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
);


2)deleta tabelas de movimentação

DELETE FROM autoxproc_opmexopme ;
DELETE FROM autoxproc_opmexdiag;
DELETE FROM autoxproc_opmexmarca;
DELETE FROM autoxproc_opmexkit;
DELETE FROM autoxproc_opmextipo;
DELETE FROM autoxproc_opme;


 delete kits e tipo_opme
BEGIN
    ------------------------------------------------------------------
    -- kit_cirurgiasxmat
    ------------------------------------------------------------------
    DELETE FROM kit_cirurgiasxmat
    WHERE item_id IN (
        SELECT kci.id
        FROM kit_cirurgiasxitens kci
             JOIN tipo_proc_opmexkit tpk
               ON tpk.kit_id = kci.kit_id
        WHERE tpk.tipo_id IN (
            1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
        )
    );

    ------------------------------------------------------------------
    -- kit_cirurgiasxitens
    ------------------------------------------------------------------
    DELETE FROM kit_cirurgiasxitens
    WHERE kit_id IN (
        SELECT kit_id
        FROM tipo_proc_opmexkit
        WHERE tipo_id IN (
            1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
        )
    );

    ------------------------------------------------------------------
    -- marcas
    ------------------------------------------------------------------
    DELETE FROM tipo_proc_opmexkitxmarca
    WHERE tipokit_id IN (
        SELECT id
        FROM tipo_proc_opmexkit
        WHERE tipo_id IN (
            1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
        )
    );

    ------------------------------------------------------------------
    -- vínculo tipo x kit
    ------------------------------------------------------------------
    DELETE FROM tipo_proc_opmexkit
    WHERE tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    );

    ------------------------------------------------------------------
    -- vínculo tipo x exame
    ------------------------------------------------------------------
    DELETE FROM tipo_proc_opmexexame
    WHERE tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    );

    ------------------------------------------------------------------
    -- vínculo tipo x especialidade
    ------------------------------------------------------------------
    DELETE FROM tipo_proc_opmexespec
    WHERE tipo_id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    );

    ------------------------------------------------------------------
    -- kits
    ------------------------------------------------------------------
    DELETE FROM kit_cirurgias
    WHERE id IN (
        SELECT kit_id
        FROM tipo_proc_opmexkit
        WHERE tipo_id IN (
            1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
        )
    );

    ------------------------------------------------------------------
    -- tipos
    ------------------------------------------------------------------
    DELETE FROM tipo_proc_opme
    WHERE id IN (
        1,42,43,2,6,11,25,26,32,12,10,13,14,15,60,40,41,61
    );

 
END;
