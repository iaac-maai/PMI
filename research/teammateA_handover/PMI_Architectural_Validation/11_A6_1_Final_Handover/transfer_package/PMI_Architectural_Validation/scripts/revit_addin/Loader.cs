// Thin Revit command that loads bin/PmiBuildCore.dll from bytes on every run,
// so the build code can be recompiled without restarting Revit.
using System;
using System.IO;
using System.Reflection;
using Autodesk.Revit.Attributes;
using Autodesk.Revit.DB;
using Autodesk.Revit.UI;

namespace PmiBuildLoader
{
    [Transaction(TransactionMode.Manual)]
    public class Run : IExternalCommand
    {
        public Result Execute(ExternalCommandData data, ref string message, ElementSet elements)
        {
            string dir = Path.GetDirectoryName(typeof(Run).Assembly.Location);
            var asm = Assembly.Load(File.ReadAllBytes(Path.Combine(dir, "PmiBuildCore.dll")));
            var cmd = (IExternalCommand)Activator.CreateInstance(asm.GetType("PmiBuild.BuildAll"));
            return cmd.Execute(data, ref message, elements);
        }
    }
}
