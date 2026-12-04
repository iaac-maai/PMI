from decimal import Decimal as D
import unittest
from quantities import Input, State
import cost_calculation as cost
import carbon_calculation as carbon
import duration_calculation as duration
from objectives import Objective as O
from synthetic_alternatives import SyntheticAlternative, evaluate


def inp(value, unit):
    return Input(D(value),unit,"synthetic:test")


class Calculations(unittest.TestCase):
    def test_cost_and_missing_or_bad_unit(self):
        rows=[cost.CostLine("concrete",inp(2,"m3"),inp(5,"EUR/m3")),
              cost.CostLine("rebar",inp(3,"kg"),inp(4,"EUR/kg"))]
        self.assertEqual(cost.calculate(rows,"EUR","basis").value,D(22))
        missing=Input(None,"EUR/kg","synthetic:no-rate",State.MISSING)
        self.assertIsNone(cost.calculate([cost.CostLine("rebar",inp(3,"kg"),missing)],"EUR","basis").value)
        self.assertEqual(cost.calculate(rows,"USD","basis").status,State.UNRESOLVED)

    def test_carbon_module_and_declared_amount(self):
        product=carbon.CarbonLine("rebar","A1-A3",inp(50,"kg"),inp(20,"kgCO2e/kg"),D(100))
        self.assertEqual(carbon.calculate([product],["A1-A3"],"upfront").value,D(10))
        self.assertIsNone(carbon.calculate([product],["A1-A3","A4"],"upfront").value)
        with self.assertRaises(ValueError):
            carbon.calculate([product],["A1-A3","A1"],"upfront")

    def test_fixed_crew_working_hours(self):
        resources=[duration.Resource("formworker",inp(24,"formworker.hour"),inp(3,"formworker.unit")),
                   duration.Resource("crane",inp(10,"crane.hour"),inp(1,"crane.unit"))]
        computed=duration.calculate(resources,inp(2,"working_hour"),"method")
        self.assertEqual(computed.value,D(10))
        self.assertFalse(computed.real_project_eligible)
        blocked=duration.calculate([duration.Resource("labour",inp(1,"labour.hour"),inp(0,"labour.unit"))],
                                   inp(0,"working_hour"),"method")
        self.assertIsNone(blocked.value)

    def test_multi_objective_synthetic_and_hard_feasibility(self):
        def row(id, a, b, feasibility):
            return SyntheticAlternative(id,"a"*64,feasibility,{
                O.COST:cost.calculate([cost.CostLine("material",inp(1,"kg"),inp(a,"EUR/kg"))],"EUR","scope"),
                O.ENVIRONMENT:carbon.calculate([carbon.CarbonLine("a","A1-A3",inp(1,"kg"),
                                                                 inp(b,"kgCO2e/kg"),D(1))],["A1-A3"],"same")
            })
        r=evaluate([row("lower-cost",2,4,"feasible"),row("lower-carbon",4,2,"feasible"),
                    row("infeasible",0,0,"infeasible")],{O.COST:("scope","EUR"),O.ENVIRONMENT:("same","kgCO2e")},
                   {O.COST:D("0.75"),O.ENVIRONMENT:D("0.25")},
                   {O.COST:(D(0),D(10)),O.ENVIRONMENT:(D(0),D(10))})
        self.assertEqual(r["pareto"],["lower-carbon","lower-cost"])
        self.assertEqual(r["selected"],["lower-cost"])
        self.assertNotIn("infeasible",r["hypothetical_vectors"])
        self.assertFalse(r["real_project_eligible"])
