from src.etl.normaliser import normalize_year, normalize_ticker


# ------------------
# normalize_year()
# ------------------

def test_year_int():
    assert normalize_year(2024) == 2024

def test_year_float():
    assert normalize_year(2024.0) == 2024

def test_year_string():
    assert normalize_year("2024") == 2024

def test_year_range():
    assert normalize_year("2023-24") == 2023

def test_year_none():
    assert normalize_year(None) is None

def test_year_nan():
    import numpy as np

    assert normalize_year(np.nan) is None

def test_year_space():
    assert normalize_year(" 2022 ") == 2022

def test_year_decimal():
    assert normalize_year("2021.0") == 2021

def test_year_2020():
    assert normalize_year(2020) == 2020

def test_year_2019():
    assert normalize_year(2019) == 2019

def test_year_2018():
    assert normalize_year("2018") == 2018

def test_year_2017():
    assert normalize_year("2017-18") == 2017

def test_year_2016():
    assert normalize_year(2016.0) == 2016

def test_year_2015():
    assert normalize_year("2015") == 2015

def test_year_2014():
    assert normalize_year("2014-15") == 2014

def test_year_2013():
    assert normalize_year(2013) == 2013

def test_year_2012():
    assert normalize_year("2012") == 2012

def test_year_2011():
    assert normalize_year("2011-12") == 2011

def test_year_2010():
    assert normalize_year(2010.0) == 2010

def test_year_2009():
    assert normalize_year("2009") == 2009


def test_year_2008_range():
    assert normalize_year("2008-09") == 2008


def test_year_2007_decimal():
    assert normalize_year("2007.0") == 2007


# ------------------
# normalize_ticker()
# ------------------

def test_ticker_upper():
    assert normalize_ticker("tcs") == "TCS"

def test_ticker_spaces():
    assert normalize_ticker(" infy ") == "INFY"

def test_ticker_none():
    assert normalize_ticker(None) is None

def test_ticker_hdfc():
    assert normalize_ticker("hdfc") == "HDFC"

def test_ticker_reliance():
    assert normalize_ticker("reliance") == "RELIANCE"

def test_ticker_icici():
    assert normalize_ticker("icici") == "ICICI"

def test_ticker_sbin():
    assert normalize_ticker("sbin") == "SBIN"

def test_ticker_ltim():
    assert normalize_ticker("ltim") == "LTIM"

def test_ticker_trim():
    assert normalize_ticker(" tcs ") == "TCS"

def test_ticker_bajaj():
    assert normalize_ticker("bajaj") == "BAJAJ"

def test_ticker_wipro():
    assert normalize_ticker("wipro") == "WIPRO"

def test_ticker_hcl():
    assert normalize_ticker("hcl") == "HCL"

def test_ticker_axis():
    assert normalize_ticker("axis") == "AXIS"

def test_ticker_kotak():
    assert normalize_ticker("kotak") == "KOTAK"

def test_ticker_asian():
    assert normalize_ticker("asian") == "ASIAN"


def test_ticker_numeric_string():
    assert normalize_ticker("123") == "123"


def test_ticker_already_upper():
    assert normalize_ticker("TCS") == "TCS"

