CREATE TABLE IF NOT EXISTS raw_historical_covid (
    objectid BIGINT PRIMARY KEY,
    extract TEXT,
    ncovidconf DOUBLE PRECISION,
    ndischcovidconf DOUBLE PRECISION,
    adcconf DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS raw_county_covid (
    objectid BIGINT PRIMARY KEY,
    countyname TEXT,
    populationcensus16 DOUBLE PRECISION,
    date_time_stamp TEXT,
    confirmed_covid_19_cases_cumulative DOUBLE PRECISION,
    populationproportioncovidcases DOUBLE PRECISION,
    confirmedcoviddeaths DOUBLE PRECISION,
    confirmedcovidrecovered DOUBLE PRECISION,
    shape_area DOUBLE PRECISION,
    shape_length DOUBLE PRECISION
);
