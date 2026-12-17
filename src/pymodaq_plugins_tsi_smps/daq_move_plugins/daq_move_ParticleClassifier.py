
from typing import Union, List, Dict
from pymodaq.control_modules.move_utility_classes import (DAQ_Move_base, comon_parameters_fun,
                                                          main, DataActuatorType, DataActuator)
from pymodaq.control_modules.daq_move_ui.utils import UiType

from pymodaq_utils.utils import ThreadCommand  # object used to send info back to the main thread
from pymodaq_gui.parameter import Parameter

from pymodaq_plugins_tsi_smps.hardware.tsi3082 import TSI3082_Wrapper

class DAQ_Move_ParticleClassifier(DAQ_Move_base):
    """ Instrument plugin class for an actuator.
    
    This object inherits all functionalities to communicate with PyMoDAQ’s DAQ_Move module through inheritance via
    DAQ_Move_base. It makes a bridge between the DAQ_Move module and the Python wrapper of a particular instrument.

    TODO Complete the docstring of your plugin with:
        * The set of controllers and actuators that should be compatible with this instrument plugin.
        * With which instrument and controller it has been tested.
        * The version of PyMoDAQ during the test.
        * The version of the operating system.
        * Installation instructions: what manufacturer’s drivers should be installed to make it run?

    Attributes:
    -----------
    controller: object
        The particular object that allow the communication with the hardware, in general a python wrapper around the
         hardware library.
         
    # TODO add your particular attributes here if any

    """
    is_multiaxes = False
    _axis_names: Union[List[str], Dict[str, int]] = ['Particle Diameter']  
    _controller_units: Union[str, List[str]] = 'nm'  
    _epsilons: Union[float, List[float]] = 0.1  


    data_actuator_type = DataActuatorType.DataActuator  # keep this line: move_abs / move_rel receive a DataActuator (with
    # units) and get_actuator_value returns one. The default of the PyMoDAQ base class is DataActuatorType.float, only
    # kept for old plugins (a plain float in the axis unit is exchanged instead): do not remove this line, and do not
    # use DataActuatorType.float in a new plugin.

    #todo: set the correct values for these two variables (pymodaq>5.3.0 only, if developing using lower version, just
    # remove the two lines)
    ui_type = UiType.NONE  # should precise (force if possible) what should be the ui type to be used with this
    # actuator. If NONE, PyMoDAQ will use the default ui type (see preferences).
    has_encoder = True  # tell PyMoDAQ if this actuator is able to set an absolute position and read the controller
    # value. If False, you should consider having ui_type = UiType.RELATIVE


    params = [  {'title': 'Instrument USB IP:', 'name': 'instrument_ip', 'type': 'list', 'limits': TSI3082_Wrapper.get_available_devices(), 'value': '169.254.238.237',},
                {'title': 'Particle Diameter (nm):', 'name': 'particle_diameter', 'type': 'float', 'limits': [1.0, 5000.0], 'value': '50.0',},
                {'title': 'Sheath Flow (L/min):', 'name': 'sheath_flow', 'type': 'float', 'limits': [0.1, 30.0], 'value': '15.0',},
                {'title': 'DMA Voltage (V):', 'name': 'dma_voltage', 'type': 'float', 'limits': [0.0, 10000.0], 'value': '0.0',},
                {'title': 'DMA Polarity:', 'name': 'dma_polarity', 'type': 'list', 'limits': ['positive', 'negative'], 'value': 'positive'},
                ] + comon_parameters_fun(axis_names=_axis_names)


    def commit_settings(self, param: Parameter):
        """Apply the consequences of a change of value in the detector settings

        Parameters
        ----------
        param: Parameter
            A given parameter (within detector_settings) whose value has been changed by the user
        """
        if param.name() == 'particle_diameter':
            self.controller.particle_diameter = param.value()
        elif param.name() == 'sheath_flow':
            self.controller.sheath_flow = param.value()
        elif param.name() == 'dma_voltage':
            self.controller.dma_voltage = param.value()
        elif param.name() == 'dma_polarity':
            self.controller.dma_polarity = param.value()
        else:
            pass



    def ini_attributes(self):
        self.controller: TSI3082_Wrapper = None

    def ini_stage(self, controller=None):
        """Actuator communication initialization

        Parameters
        ----------
        controller: (object)
            custom object of a PyMoDAQ plugin (Slave case). None if only one actuator by controller (Master case)

        Returns
        -------
        info: str
        initialized: bool
            False if initialization failed otherwise True
        """
        if self.is_master:  
            self.params.child('instrument_ip').setLimits(TSI3082_Wrapper.get_available_devices())
            ip = self.params.child('instrument_ip').value()
            self.controller = TSI3082_Wrapper(ip=ip)  
            self.controller.control_mode = 'OPEN'
            initialized = True
        else:
            self.controller = controller
            initialized = True

        info = "TSI 3082 DMA initialized"
        return info, initialized



    def close(self):
        """Terminate the communication protocol"""
        if self.is_master and self.controller is not None:
             self.controller.close()
    
    
    def get_actuator_value(self) -> DataActuator:
        """Get the current value from the hardware with scaling conversion.

        Returns
        -------
        float: The position obtained after scaling conversion.
        """
        pos = DataActuator(data=self.controller.particle_diameter, 
                           units=self.axis_unit)
        pos = self.get_position_with_scaling(pos)
        return pos

    def move_abs(self, value: DataActuator):
        """ Move the actuator to the absolute target defined by value

        Parameters
        ----------
        value: DataActuator
            Absolute target, with units. (With the backcompatibility DataActuatorType.float it would be a plain float,
            already expressed in the axis unit, but new plugins should not use it.)
        """

        value = self.check_bound(value)  #if user checked bounds, the defined bounds are applied here ## TODO for your custom plugin
        self.target_value = value
        value = self.set_position_with_scaling(value)  # apply scaling if the user specified one
        self.controller.particle_diameter = value.value(self.axis_unit)    
        self.emit_status(ThreadCommand('Update_Status', ['Some info you want to log']))

    def move_rel(self, value: DataActuator):
        """ Move the actuator to the relative target actuator value defined by value

        Parameters
        ----------
        value: DataActuator
            Relative displacement, with units (convert it with value.value(self.axis_unit) before sending it to the
            controller, see move_abs).
        """
        value = self.check_bound(self.current_value + value) - self.current_value
        self.target_value = value + self.current_value
        value = self.set_position_relative_with_scaling(value)
        self.controller.particle_diameter = value.value(self.axis_unit)  
        self.emit_status(ThreadCommand('Update_Status', ['Some info you want to log']))


if __name__ == '__main__':
    main(__file__)
